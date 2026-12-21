# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Where VisionClaw acts, checked by plain code right before it acts (claw/verify.py). The owner said on 2026-11-24,
after "type hello there" went nowhere inside NVDA: "visionclaw must always verify the current app, object, control,
window, state, role, and whether browse mode is enabled or focus mode is enabled before acting", and: "and class, too.
and any other object properties I may have forgotten to mention. including in web browsers, websites, and all
foreground apps. current window and everything in it should take priority."

The places are made up in the form gototools.spot gives them; the add-on's side, with stand-ins for NVDA, is in
tests/test_nvda_stub.py.

  python tests/test_verify.py
"""
import os

import harness  # noqa: F401
from visionClaw.claw import errors, readback, verify

NOTEPAD = {"app": "notepad", "title": "Untitled - Notepad", "window": 1001, "windowClass": "Notepad", "windowRole": "FRAME",
	"focusRole": "DOCUMENT", "focusRoleText": "document", "focusName": "Text editor", "focusClass": "RichEditD2DPT",
	"focusStates": ["FOCUSED", "FOCUSABLE", "MULTILINE", "EDITABLE"], "browse": None, "own": False}


def at(**changes):
	place = dict(NOTEPAD)
	place.update(changes)
	return place


def refused(sentence):
	"""A refusal is sorted as one by plain code, so that it is not tried again in another form."""
	return bool(sentence) and errors.sort(sentence).category == "refused" and "visionclaw cannot" not in sentence.lower()


# --- Typing: where it goes is checked first ---

# A program's text: typed.
assert verify.typing(NOTEPAD) == "", verify.typing(NOTEPAD)
assert verify.typing(at(focusRole="EDITABLETEXT", focusRoleText="edit", focusName="Search", focusStates=["FOCUSED"])) == ""
# A web page in focus mode: typed. In browse mode, letters move NVDA's reading position: nothing is typed, and the
# sentence says how to turn on focus mode, with keys every keyboard has.
web = at(app="chrome", title="Shop - Google Chrome", windowClass="Chrome_WidgetWin_1", focusRole="EDITABLETEXT",
	focusRoleText="edit", focusName="Search the shop", focusStates=["FOCUSED", "EDITABLE"], browse=False)
assert verify.typing(web) == ""
said = verify.typing(at(**dict(web, browse=True)))
assert refused(said) and "browse mode" in said and "NVDA+Space" in said and "Enter" in said and said.startswith("Nothing was typed"), said
# A button: a space would press it. A check box, a link, a menu item, a tab: the same. Nothing is typed.
for role, shown in (("BUTTON", "button"), ("CHECKBOX", "check box"), ("LINK", "link"), ("MENUITEM", "menu item"),
		("TAB", "tab"), ("RADIOBUTTON", "radio button"), ("TOGGLEBUTTON", "toggle button"), ("SLIDER", "slider")):
	said = verify.typing(at(focusRole=role, focusRoleText=shown, focusName="Save", focusStates=["FOCUSED", "FOCUSABLE"]))
	assert refused(said) and f"the {shown} \"Save\"" in said and said.startswith("Nothing was typed"), (role, said)
# A control of those kinds that says it can be edited takes text all the same.
assert verify.typing(at(focusRole="BUTTON", focusRoleText="button", focusStates=["EDITABLE"])) == ""
# A list takes letters as a way to jump to an item, which is a keyboard way of its own: not refused.
assert verify.typing(at(focusRole="LISTITEM", focusRoleText="list item", focusName="Budget.xlsx", focusStates=["SELECTED"])) == ""
# Read-only and unavailable: nothing is typed, and the sentence says which.
said = verify.typing(at(focusRole="EDITABLETEXT", focusRoleText="edit", focusName="Licence", focusStates=["READONLY"]))
assert refused(said) and "read-only" in said, said
said = verify.typing(at(focusRole="EDITABLETEXT", focusRoleText="edit", focusName="Port", focusStates=["UNAVAILABLE"]))
assert refused(said) and "unavailable" in said, said
# A terminal takes typing whatever it says of itself.
assert verify.typing(at(app="windowsterminal", focusRole="TERMINAL", focusRoleText="terminal", focusStates=["READONLY"])) == ""
# NVDA itself in front, with nothing of it that takes text: the hidden window NVDA raises for a question, found inside
# NVDA on 2026-11-24. A field of NVDA's own settings takes text.
said = verify.typing(at(app="nvda", title="NVDA", windowClass="wxWindowNR", focusRole="FRAME", focusRoleText="frame",
	focusName="NVDA", focusStates=[]))
assert refused(said) and "NVDA" in said, said
assert verify.typing(at(app="nvda", title="NVDA Settings", focusRole="EDITABLETEXT", focusRoleText="edit", focusName="Rate")) == ""
# Nothing that could be read hides nothing: the place is not known, so nothing is held against it.
assert verify.typing({}) == ""

# --- The window: the one there was before the question, or nothing is done ---

assert verify.moved(NOTEPAD, at()) == ""
# The same window whose title changed (Notepad adds a star after typing): the same window.
assert verify.moved(NOTEPAD, at(title="*Untitled - Notepad")) == ""
said = verify.moved(NOTEPAD, at(app="explorer", title="Downloads", window=2002, windowClass="CabinetWClass"))
assert refused(said) and "Untitled - Notepad" in said and "Downloads" in said and "ask again" in said, said
# Another window of the same program, told by its handle; and by its class where no handle could be read.
said = verify.moved(NOTEPAD, at(window=1003, title="Save as", windowClass="#32770"))
assert refused(said) and "Save as" in said, said
assert verify.moved(at(window=0), at(window=0, windowClass="#32770", title="Save as"))
assert verify.moved(at(window=0), at(window=0, title="*Untitled - Notepad")) == ""
# What could not be read moves nothing.
assert verify.moved({}, NOTEPAD) == "" and verify.moved(NOTEPAD, {}) == ""

# --- The control: the one that had the focus before the question ---

assert verify.focusMoved(NOTEPAD, at()) == ""
# Its states may change (selected, typed into): the same control.
assert verify.focusMoved(NOTEPAD, at(focusStates=["FOCUSED"])) == ""
said = verify.focusMoved(NOTEPAD, at(focusRole="MENUITEM", focusRoleText="menu item", focusName="New", focusClass="Notepad"))
assert refused(said) and "Text editor" in said and "New" in said, said
# Another control of the same kind and name but another class: another control.
assert verify.focusMoved(NOTEPAD, at(focusClass="Edit"))
assert verify.focusMoved({}, NOTEPAD) == ""

# --- What was checked, for VisionClaw's log: never the value of a field ---

line = verify.checked(at(focusValue="my secret note"))
assert "notepad" in line and "Text editor" in line and "RichEditD2DPT" in line and "Notepad" in line, line
assert "my secret note" not in line, line
assert "focus mode" in verify.checked(web) and "browse mode" in verify.checked(at(**dict(web, browse=True)))

# --- After typing: whether the text arrived, and whether it may be typed another way without typing it twice ---
# Found inside NVDA on 2026-11-24: in Windows 11's Notepad, typed characters reached nothing, though the window and the
# control were the right ones.
empty = {"value": "", "line": "", "protected": False, "readable": True}
assert not readback.holdsTyped("hello there", empty) and readback.holdsTyped("hello there", dict(empty, line="hello there"))
assert readback.holdsTyped("hello there", dict(empty, value="Dear Sam, hello there"))
# Text of several lines (the chat's answer typed into a program, Group 8b, idea 14): where NVDA reads only the line at the
# caret, that line is the last one typed.
assert readback.holdsTyped("Dear Sam,\nThank you.\nJosh", dict(empty, line="Josh"))
assert not readback.holdsTyped("Dear Sam,\nThank you.\nJosh", dict(empty, line="Dear Sam,"))
assert readback.holdsTyped("Dear Sam,\nThank you.", dict(empty, value="Dear Sam,\r\nThank you."))
assert readback.nothingArrived(empty, dict(empty)), "NVDA read the line before and after, and nothing changed"
assert not readback.nothingArrived(empty, dict(empty, line="hello")), "something changed: it may have arrived in part"
assert not readback.nothingArrived(dict(empty, readable=False), dict(empty, readable=False)), "NVDA could not tell"
assert not readback.nothingArrived(empty, dict(empty, readable=False))
assert not readback.nothingArrived(dict(empty, protected=True), dict(empty, protected=True)), "a password field is never read"
assert not readback.nothingArrived(None, empty) and not readback.nothingArrived(empty, None)

# Every sentence the user is told is whole, and names no key a keyboard may lack.
for sentence in (verify.typing(at(**dict(web, browse=True))), verify.moved(NOTEPAD, at(window=9, title="Other"))):
	for key in ("Page Up", "Page Down", "Home", "End", "Insert", "Applications key"):
		assert key not in sentence, (key, sentence)

# A store app is named after itself, not after Windows' frame around it: found inside NVDA on 2026-11-25, the game Pinball
# Star was "applicationframehost" in the answer and in the file of layouts.
assert verify.programOf("ApplicationFrameHost", "pinball") == "pinball"
assert verify.programOf("applicationframehost", "") == "applicationframehost", "nothing better is known"
assert verify.programOf("notepad", "pinball") == "notepad" and verify.programOf("", "x") == ""
# The focus waited for after a question: the same control, or nothing known, is steady.
assert verify.sameFocus(NOTEPAD, NOTEPAD) and verify.sameFocus({}, NOTEPAD)
assert not verify.sameFocus(NOTEPAD, dict(NOTEPAD, focusName="File", focusRole="MENUITEM"))

# Which field of a web page the words ask to type into (docs/PLAN-small-steps.md, S5): only "in" or "into" before the end
# names one; the text to be typed is taken out first, so that words inside it are never taken for the field.
assert verify.fieldWords("type hello into the search box", "hello") == ("search box", True)
assert verify.fieldWords("enter my email address in the email field.", "my email address") == ("email field", True)
assert verify.fieldWords('type "meet me in the hall" into the message field', "meet me in the hall") == ("message field", True)
assert verify.fieldWords("type hello in Search the shop", "hello") == ("Search the shop", False)
assert verify.fieldWords("type hello world in uppercase", "hello world") == ("uppercase", False)
assert verify.fieldWords("type hello there", "hello there") == ("", False)
assert verify.fieldWords("type in hello", "hello") == ("", False)
assert verify.fieldWords("", "") == ("", False)
assert "{field}" in verify.FOCUS_MODE_TEXT and "Escape or NVDA+Space" in verify.FOCUS_MODE_TEXT

# Found inside NVDA on 2026-12-05 on wikipedia.org: "type hello into the search box." typed into the page's language box
# and pressed Enter. "search" in "the search box" had been taken for a wish to search, nothing checked before the typing
# that the focus took typed text, and Enter was pressed after a read-back that did not find the text. The owner: "use its
# various small to large AI models in a much smarter way which tests and verifies each step before and after the step is
# executed."
# The field's name ends before what is to be done after the typing.
assert verify.fieldWords("type hello into the search box and search", "hello") == ("search box", True)
assert verify.fieldWords("type hello into the search field, then press enter", "hello") == ("search field", True)
assert verify.fieldWords("type cats in the search bar and then search", "cats") == ("search bar", True)
assert verify.fieldWords("type hello into Search the shop", "hello") == ("Search the shop", False), "a field's own name stays whole"
# Enter is pressed only where the words ask to search, send or press it, never because a field is called a search box.
for words, typed in (("type hello into the search box.", "hello"), ("put my name in the sign in form", "my name"),
		("type go home into the search bar", "go home"), ('type "send it" into the message field', "send it"),
		("type hello into the search field", "hello"), ("enter cats in the search engine box", "cats")):
	assert not verify.pressesEnter(words, typed), words
for words, typed in (("type cats into the search box and search", "cats"), ("type hello into the search field and press enter", "hello"),
		("search for cats in the search box", "cats"), ("type hello in the message field and send it", "hello"),
		("type hello into the box and hit enter", "hello"), ("type my code and submit", "my code")):
	assert verify.pressesEnter(words, typed), words
# After a field of a page was put into focus mode, the focus must be on something that takes typed text: an edit field, or
# a control that says it can be edited. A list to choose from (a select) and the page itself do not; nothing is typed there.
fieldPlace = at(**dict(web, focusStates=["FOCUSED"]))
assert verify.inField(fieldPlace, "Search Wikipedia edit field") == ""
assert verify.inField(at(**dict(web, focusRole="COMBOBOX", focusRoleText="combo box", focusStates=["FOCUSED", "EDITABLE"])), "x") == ""
said = verify.inField(at(**dict(web, focusRole="COMBOBOX", focusRoleText="combo box", focusName="Search language",
	focusStates=["FOCUSED"])), "Search Wikipedia edit field")
assert refused(said) and said.startswith("Nothing was typed") and "the combo box \"Search language\"" in said and \
	"Search Wikipedia edit field" in said, said
said = verify.inField(at(**dict(web, focusRole="DOCUMENT", focusRoleText="document", focusName="Wikipedia", focusStates=["FOCUSED"])),
	"Search Wikipedia edit field")
assert refused(said) and "the document \"Wikipedia\"" in said, said
assert refused(verify.inField(at(**dict(web, focusStates=["FOCUSED", "READONLY"])), "x")), "a read-only field takes no text"
assert verify.inField({}, "x") == "", "what could not be read is held against nothing"
# A field of a page takes typed text where it is an edit field, or a combo box that says it can be edited; a list to choose
# from, a check box and a button do not.
assert verify.takesText({"kind": "edit field"}) and verify.takesText({"kind": "edit field", "editable": True})
assert verify.takesText({"kind": "combo box", "editable": True})
assert not verify.takesText({"kind": "combo box"}) and not verify.takesText({"kind": "combo box", "editable": False})
assert not verify.takesText({"kind": "edit field", "editable": False}) and not verify.takesText({"kind": "button"})
assert not verify.takesText({"kind": "checkbox"}) and not verify.takesText({})

# A field that already holds text. Found inside NVDA on 2026-12-05 on wikipedia.org: "type cats into the search box and
# search" typed cats after the hello that was still there, and Wikipedia searched for hellocats. The owner chose "Ask every
# time": the user is asked whether to replace it, add to it or stop, unless their own words say which. The text to be
# typed is taken out before the words are read, so that a word inside it says nothing.
for words, typed in (("type cats into the search box, replacing what is there", "cats"),
		("replace the text in the search box with cats", "cats"), ("clear the search box and type cats", "cats"),
		("type cats into the search box instead of what is there", "cats"), ("overwrite the search box with cats", "cats"),
		("type cats into the search box in place of what it holds", "cats")):
	assert verify.fillWay(words, typed) == verify.REPLACE, words
for words, typed in (("add cats to what is in the search box", "cats"), ("append cats to the search box", "cats"),
		("type cats after what is in the search box", "cats"), ("add cats to the search box", "cats"),
		("type cats into the search box and keep what is there", "cats")):
	assert verify.fillWay(words, typed) == verify.ADD, words
for words, typed in (("type cats into the search box and search", "cats"), ("type hello into the search box.", "hello"),
		('type "replace this" into the message field', "replace this"), ("type add milk to the list into the notes field", "add milk to the list"),
		("type clear skies into the search box", "clear skies"), ("type keep calm into the box", "keep calm"), ("", "")):
	assert verify.fillWay(words, typed) is None, words
# The words that say which way are no part of the field's name.
assert verify.fieldWords("type cats into the search box, replacing what is there", "cats") == ("search box", True)
assert verify.fieldWords("type cats into the search box and keep what is there", "cats") == ("search box", True)
assert verify.fieldWords("type cats into the search box instead of what is there", "cats") == ("search box", True)
assert verify.fieldWords("type cats into the search box, replacing what is there, and search", "cats") == ("search box", True)
assert verify.fieldWords("replace the text in the search box with cats", "cats") == ("search box", True)
assert verify.pressesEnter("type cats into the search box, replacing what is there, and search", "cats")
assert not verify.pressesEnter("type cats into the search box, replacing what is there", "cats")
# After Control+A, checked before anything is typed: where NVDA reads the field's text and its selection, all of it must be
# selected; else typing would add to what is there, and nothing is typed. What cannot be read is held against nothing.
assert verify.allSelected({"text": "hello", "selection": "hello"}, "Search Wikipedia edit field") == ""
assert verify.allSelected({"text": "hello\n", "selection": "hello"}, "x") == "", "a line end NVDA adds is no text"
said = verify.allSelected({"text": "hello there", "selection": ""}, "Search Wikipedia edit field")
assert refused(said) and said.startswith("Nothing was typed") and "Control+A" in said and "Search Wikipedia edit field" in said, said
assert "hello" not in said, "what a field holds is never said"
assert refused(verify.allSelected({"text": "hello there", "selection": "there"}, "x"))
assert verify.allSelected({"value": "hello"}, "x") == "" and verify.allSelected(None, "x") == ""
assert verify.allSelected({"text": "hello", "selection": "", "protected": True}, "x") == ""

# Checked before the step (the owner, 2026-12-05): the text to be typed is a model's field, so it is held against the
# user's own words. In them, case, quotes and spacing aside: typed after the usual question. Not in them: a model wrote
# it, and the user is asked every time, with a sentence that says so (verify.NOT_SAID).
for words, typed in (("type hello into the search box.", "hello"), ("type Hello There into the search field", "hello  there"),
		('type "garden gloves" and search', "garden gloves"), ("please type it's fine", "its fine"),
		("type hello", "Hello"), ("write dear sam, thank you. into the message field", "Dear Sam, thank you.")):
	assert verify.typedSaid(words, typed), (words, typed)
for words, typed in (("type my email address into the email field", "sam@example.com"), ("type today's date", "5 December 2026"),
		("type a thank you note", "Thank you very much for your help."), ("type hello", "hello world"),
		("type hello", ""), ("", "hello"), ("type it", "hunter2")):
	assert not verify.typedSaid(words, typed), (words, typed)
assert "not in your own words" in verify.NOT_SAID and "model" in verify.NOT_SAID
# What plain code knows is never left to a model: where the user's own words ask to have today's date typed, the date is
# taken from the computer's clock. Found inside NVDA on 2026-12-05: asked for today's date, Qwen3.5 9B wrote 2026-01-01.
# Kept narrow: only a thing to do that begins with a word for typing, followed at once by the date of today.
for words in ("type today's date into the search box.", "type todays date", "please enter the current date into the date field",
		"write the date today in the box", "Type today’s date and search", "put today's date into the message",
		"open notepad and type today's date"):
	assert verify.nowAsked(words) == verify.DATE, words
for words in ("type hello into the search box", 'type "today\'s date" into the search box', "what is today's date",
		"type the date 5 March 2027 into the date field", "type hello into the date field", "set the date picker to today",
		"type the current date field's label", "find today's date on the page", "type my name", "type the date", ""):
	assert verify.nowAsked(words) is None, words
assert "clock" in verify.FROM_CLOCK and "model" in verify.FROM_CLOCK
# A field found in a window's picture: the item a model chose is held against what the words call the field, with the
# text to be typed taken out first, so that a word of the text never names an item.
assert verify.fieldFits("type hello into the search box", "hello", "Search")
assert verify.fieldFits("type hello into the message field", "hello", "Message:")
assert not verify.fieldFits("type hello into the search box", "hello", "Hello world")
assert not verify.fieldFits("type send into the message field", "send", "Send")
assert verify.fieldFits("type hello", "hello", "Search"), "words that name no field are held against nothing"
assert verify.fieldFits("type hello into it", "hello", "Search") and verify.fieldFits("", "hello", "Search")

# --- Keys pressed for the user: the check before the step (press_keys; the owner's rule of 2026-12-05) ---
# The keys are a field a model fills in. They are held against the user's own words: a key the words name, however
# they say it, is pressed after the usual question; a key the words do not name is the model's choice and is asked
# about every time (the add-on, nvdatools.keysNote). On the code before it there was no such check.
for words, key in (("press control+s", "control+s"), ("press ctrl s", "control+s"), ("punch in control c", "control+c"),
		("send control s to this program", "ctrl+s"), ("press Alt plus F4", "alt+f4"), ("do alt-f4", "alt+f4"),
		("press shift control s", "control+shift+s"), ("hit escape", "escape"), ("hit esc", "escape"),
		("press the page down key", "pageDown"), ("press alt+e, then p", "p"), ("press alt+e, then p", "alt+e"),
		("press tab and enter", "enter"), ("press tab and enter", "tab"), ("please press f5 to reload", "f5"),
		("use the escape key here", "escape"), ("press return", "enter"), ("press the down arrow twice", "downArrow"),
		("open notepad, then press control n", "control+n"), ("press windows d", "windows+d")):
	assert verify.keySaid(words, key), (words, key)
for words, key in (("copy this", "control+c"), ("close this window", "alt+f4"), ("list the controls", "control+s"),
		("go to the end of the document", "end"), ("go to the end of the document", "control+end"),
		("switch to the next tab", "control+tab"), ("switch to the next tab", "tab"), ("press control s", "control+shift+s"),
		("scroll down a page", "pageDown"), ("enter my name", "enter"), ("press a key", "a"), ("press alt+e, then p", "v"),
		("press any key to go on", "a"), ("I pressed a key", "a"),
		("", "enter"), ("press enter", "")):
	assert not verify.keySaid(words, key), (words, key)
# A key the words do not name, but of which the notes on Windows' own keys (written from Microsoft's page) say that it
# does what the words ask: the key's own verb there is a word of the request. Only the verb is compared: it is a leniency
# that leaves the older behaviour, never a reason to press more.
with open(os.path.join(harness.PLUGIN_DIR, "claw", "knowledge", "windows-keyboard.md"), encoding="utf-8") as notesFile:
	keyNotes = notesFile.read()
for words, key in (("copy this", "control+c"), ("copy the selected text", "ctrl+c"), ("paste it", "control+v"),
		("cut that", "control+x"), ("save this file", "control+s"), ("I am saving this", "control+s"),
		("close this window", "alt+f4"), ("select everything", "control+a"), ("I copied nothing, copy it again", "control+c")):
	assert verify.keyInNotes(words, key, keyNotes), (words, key)
for words, key in (("copy this", "control+v"), ("paste it", "control+c"), ("save this file", "alt+f4"),
		("go to the next heading", "h"), ("copy this", "enter"), ("copy this", "control+shift+c"), ("", "control+c"),
		("make it bold", "control+b"), ("make a new folder", "control+b"), ("move this file", "windows+t"),
		("press control s", "enter"), ("press the button", "enter")):
	assert not verify.keyInNotes(words, key, keyNotes), (words, key)
assert not verify.keyInNotes("copy this", "control+c", ""), "without the notes nothing is tied"
assert verify.unsaidKeys("copy this", ["control+c"], keyNotes) == []
assert verify.unsaidKeys("copy this", ["control+c"], "") == ["control+c"]
assert verify.unsaidKeys("paste it", ["alt+e", "p"], keyNotes) == ["alt+e", "p"]
assert verify.unsaidKeys("press alt+e, then p", ["alt+e", "p"], "") == []
assert verify.unsaidKeys("close this", ["alt+f4", "enter"], keyNotes) == ["enter"]
# A key with the NVDA key is a command of NVDA itself: sent by a program it does not reach NVDA (keyboardHandler.py,
# release-2026.3.1: send injects the keys and NVDA ignores what it injects itself), so it is never pressed this way.
assert verify.nvdaKey(["control+s", "NVDA+f12"]) == "NVDA+f12" and verify.nvdaKey(["nvda+t"]) == "nvda+t"
assert verify.nvdaKey(["control+s", "insert", "enter"]) == "" and verify.nvdaKey([]) == ""
assert refused(verify.NVDA_KEY.format(key="NVDA+t")), verify.NVDA_KEY
# Enter or Space as the first key presses what has the focus where that is a button, a link or a menu item: its name is
# given, so that a button that buys is asked about (shopping.isPurchase), as a click on it is.
BUY = at(focusRole="BUTTON", focusRoleText="button", focusName="Place your order", focusStates=["FOCUSED"])
assert verify.pressedByKeys(BUY, ["enter"]) == "Place your order" and verify.pressedByKeys(BUY, ["space", "tab"]) == "Place your order"
assert verify.pressedByKeys(BUY, ["tab", "enter"]) == "", "after another key the focus may be elsewhere: not known"
assert verify.pressedByKeys(BUY, ["control+enter"]) == "" and verify.pressedByKeys(BUY, ["escape"]) == ""
assert verify.pressedByKeys(NOTEPAD, ["enter"]) == "", "Enter in a document presses nothing"
assert verify.pressedByKeys({}, ["enter"]) == "" and verify.pressedByKeys(BUY, []) == ""

# --- The value of a setting: the check before the step (set_setting; the owner's rule of 2026-12-05) ---
# On or off as the words say it; "toggle" is the other of what it is now; else nothing is said.
assert verify.boolSaid("turn off the typing echo", True, "off") is False and verify.boolSaid("enable it", False, "on") is True
assert verify.boolSaid("toggle the typing echo", True, None) is False and verify.boolSaid("flip speak typed words", False, None) is True
assert verify.boolSaid("change the typing echo", True, None) is None and verify.boolSaid("toggle it", None, None) is None
# A number: the very number in the words, or the direction the words say, from what it is now.
for words, new, current in (("set the speech rate to 70", 70, 50), ("rate 70 please", 70, 50), ("speak a bit faster", 60, 50),
		("make the voice lower", 30, 40), ("turn the volume up", 100, 90), ("set it to 5", 5, 50)):
	assert verify.numberSaid(words, new, current), (words, new, current)
for words, new, current in (("set the speech rate to 70", 7, 50), ("set the speech rate to 70", 700, 50),
		("set the rate to 7.5", 5, 50), ("speak a bit faster", 40, 50), ("speak a bit faster", 50, 50),
		("change the speech rate", 30, 50), ("faster, no, slower", 60, 50), ("speak faster", 60, None), ("", 60, 50)):
	assert not verify.numberSaid(words, new, current), (words, new, current)
# A choice: its name in the words, as whole words.
assert verify.optionSaid("set punctuation to most", "most") and verify.optionSaid("Use the voice Ben", "ben")
assert verify.optionSaid("set the pause mode to after one sentence", "After One Sentence")
assert not verify.optionSaid("change the punctuation level", "all") and not verify.optionSaid("almost done", "most")
assert not verify.optionSaid("set punctuation to most", "") and not verify.optionSaid("", "most")

# --- A name the user's own words give (verify.nameGiven), for the checks before a thing is named or made ---

# A control the user points at: "call this button Play", "name it Play", a name in quotes, a name of several words.
C = verify.CONTROL_NOUNS
for words, wrote, name in (
		("call this button Play", "", "Play"), ("name it Play", "Stop", "Play"), ("label this as Save", "", "Save"),
		("call the focused button Submit order please", "", "Submit order"),
		("this button should be called Play so I know what it is", "", "Play"),
		("give this button the name Play", "", "Play"), ("give it the label \"Send now\"", "", "Send now"),
		# Where the name ends is not sure by plain code alone; the model's copy of it, standing right there, settles it.
		("call this button Search and replace", "Search and replace", "Search and replace")):
	assert verify.nameGiven(words, wrote, C, pointed=True) == name, (words, verify.nameGiven(words, wrote, C, pointed=True))
# Words that give no name: the name is then never the user's, whatever a model wrote.
for words, wrote in (
		("name this button", "Play"), ("give this button a name", "Button"), ("label it for me", "Play"),
		("this button has no name, give it one", "OK"), ("label this control", ""),
		("the program called Notepad has a button with no label, name it", "Notepad"), ("", "Play")):
	assert verify.nameGiven(words, wrote, C, pointed=True) == "", (words, verify.nameGiven(words, wrote, C, pointed=True))
# A thing that is being made or kept: its name follows its own noun, or "under the name"; "call it" counts only with
# quotes or with the model's name right after it, because "it" may be something else.
for words, wrote, nouns, name in (
		("make a skill called quiet mail: when I say check mail, read only the subjects", "Mail", verify.SKILL_NOUNS, "quiet mail"),
		("create a new skill named 'Morning news', when I say morning news open the news site", "", verify.SKILL_NOUNS, "Morning news"),
		("write an add-on called beeper that beeps when a link gets the focus", "", verify.ADDON_NOUNS, "beeper"),
		("write an add-on that beeps on links and call it link beeper", "link beeper", verify.ADDON_NOUNS, "link beeper"),
		("keep that script as nightly", "nightly", verify.SCRIPT_NOUNS, "nightly"),
		("keep the last script under the name disk report", "x", verify.SCRIPT_NOUNS, "disk report"),
		("save it as \"disk report\"", "x", verify.SCRIPT_NOUNS, "disk report"),
		("keep the script called services", "", verify.SCRIPT_NOUNS, "services")):
	assert verify.nameGiven(words, wrote, nouns) == name, (words, verify.nameGiven(words, wrote, nouns))
for words, wrote, nouns in (
		("make a skill: when I say call it a day, lock the computer", "Lock", verify.SKILL_NOUNS),
		("make a skill for the program called Notepad that reads the title", "Notepad", verify.SKILL_NOUNS),
		("write an add-on that beeps on links and call it link beeper", "Beeper", verify.ADDON_NOUNS),
		("write an add-on to label this button Play", "Label", verify.ADDON_NOUNS),
		("write an add-on that reads the title and to call it out", "Title", verify.ADDON_NOUNS),
		("write an add-on that says the name of the focused control", "Namer", verify.ADDON_NOUNS),
		("write an add-on that beeps when a button called Save gets the focus", "Save", verify.ADDON_NOUNS),
		("keep that script as nightly", "backup", verify.SCRIPT_NOUNS), ("keep the script as it is", "it is", verify.SCRIPT_NOUNS),
		("keep that script", "last-script", verify.SCRIPT_NOUNS)):
	assert verify.nameGiven(words, wrote, nouns) == "", (words, verify.nameGiven(words, wrote, nouns))
# A short text a model wrote is made of the user's own words where every telling word of it is in them.
said = "make a skill: when I say check mail, read only the subjects"
assert verify.ownWording(said, "Check mail subjects") and not verify.ownWording(said, "Inbox reader")
assert verify.ownWording("beep when a link gets the focus", "link focus beep") and not verify.ownWording("beep when links get the focus", "Link beeper")
assert not verify.ownWording(said, "") and not verify.ownWording("", "Check mail")

print("OK")
