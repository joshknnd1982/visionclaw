# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A window, a program or a page learned quick or deep (claw/windowlearn.py), with plain Python.

The owner asked on 2026-11-23 for a quick learning mode that only uses vision and a deep one that queries every object
and uses vision besides; for how objects, controls, roles, classes, states and windows relate; told the way a blind
person who uses a screen reader understands a graphical operating system, with the keys and the layout, short unless
more is asked for; remembered and recalled. This checks, without NVDA and without a model:
- which words ask for it, with what mode and about what, and that the words of other jobs are left to them: not one
  known request and not one request of an older evaluation set is taken; the two sets written for it, before the code;
- the things of a window from NVDA's objects and from a picture: only structure, never a value, secrets hidden;
- the parts of a window, in windows of few and of many things, from what holds what and from where things are;
- the relations, each only where it was found, and none guessed;
- every sentence: short by design and nothing cut, no Markdown, nothing only sight can follow, and every key in it
  from a known source (what the program shows, NVDA's commands, the notes on Windows' keys, VisionClaw's own keys);
- the file: written and read back, a line the user changed or deleted, a quick look that never replaces a deep one;
- every lens, and that a lens names no program that is not in claw/apptypes.md and holds no key;
- the small questions: forms with enumerated answers, no example, and the check of each answer.
The tool against stand-ins for NVDA is in tests/test_nvda_stub.py.

  python tests/test_windowlearn.py
"""
import glob
import json
import os
import re
import tempfile

import harness  # noqa: F401
import answercheck
import layoutstandin as L
from visionClaw.claw import planning, scope, scrub
from visionClaw.claw import windowlearn as W

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")

# --- What the words ask ---

ASKS = {
	"deep learn this window": (W.LEARN, W.DEEP), "learn this dialog in depth": (W.LEARN, W.DEEP),
	"do a quick learn of this window": (W.LEARN, W.QUICK), "learn this app from the picture": (W.LEARN, W.QUICK),
	"learn this page deeply": (W.LEARN, W.DEEP), "thoroughly learn this program's window": (W.LEARN, W.DEEP),
	"how is this window laid out": (W.SAY, ""), "describe the layout of this program": (W.SAY, ""),
	"learn the layout of this window": (W.LEARN, ""), "give me a quick layout of this dialog": (W.SAY, W.QUICK),
	"tell me more about this window's layout": (W.MORE, ""), "only the layout of this window": (W.LAYOUT, ""),
	"list the shortcuts of this window": (W.KEYS, ""), "learn this window's keyboard shortcuts": (W.KEYS, ""),
	"what keyboard shortcuts does this dialog have": (W.KEYS, ""),
	"how are the controls in this window related": (W.RELATIONS, ""),
	"where is the save button": (W.WHERE, ""), "where's the font list in this dialog": (W.WHERE, ""),
	"what is next to the volume slider": (W.NEAR, ""), "what's below the toolbar": (W.NEAR, ""),
	"what's in the toolbar": (W.REGION, ""), "what does the menu bar have": (W.REGION, ""),
	"what changed in this window since last time": (W.CHANGED, ""),
	"give me a tour of this window": (W.TOUR, ""), "give me a deep tour of this dialog": (W.TOUR, W.DEEP),
	"stop the tour": (W.STOP, ""), "forget the layout of this window": (W.FORGET, ""),
	"forget all the layouts you learned": (W.FORGET, ""),
}
W.setState(False, False)
for said, (do, mode) in ASKS.items():
	found = W.wish(said)
	assert found is not None and found["do"] == do and found["mode"] == mode, (said, found)
assert W.wish("where is the save button in this window")["subject"] == "save button"
assert W.wish("wheres the play button in this app")["subject"] == "play button"
assert W.wish("what is next to the market table")["subject"] == "market table"
assert W.wish("what's above the ok button")["side"] == "above"
assert W.wish("what's in the toolbar")["subject"] == "toolbar"
assert W.wish("forget all the layouts you learned")["subject"] == "all"
assert W.wish("deep learn this window again")["fresh"] and not W.wish("deep learn this window")["fresh"]
assert W.modeOf("a quick look, no, a deep one") == W.DEEP and W.modeOf("deep, or rather just look") == W.QUICK
assert W.targetOf("deep learn this page") == "page" and W.targetOf("deep learn this window") == "window"
# What other jobs do stays with them: the whole-program accessibility job, the notes from the internet, one control, a
# web page's landmarks, a description, NVDA's keyboard layout, a document's page layout, a part of Windows, and a question
# about the feature itself, which is looked up.
OTHERS = (
	"learn this window", "learn this window too", "learn about this program", "learn all about this window, make a plan to fix "
	"the accessibility problems, then fix them", "what is the focused control", "explore this page", "describe this window",
	"how is this page laid out", "switch nvda to the laptop keyboard layout", "check the layout of this document",
	"open the layout tab", "what's in the system tray", "what's on my desktop", "where is my downloads folder", "where am i",
	"where is the focus", "what's next", "how do I learn a window with visionclaw", "what is deep learning mode",
	"inspect this window", "make this window accessible", "take me to the save button", "click the save button",
	"what's the shortcut for the file menu", "how do I get to the toolbar", "tell me more", "only the keys", "next", "go back",
	"more about the toolbar", "learn this program quickly online", "quick settings", "what is next to the meeting",
	"where is the recycle bin", "where is the start button", "what does this button do", "read the status bar",
	"tell me about this window's accessibility problems", "what are the keyboard shortcuts for saving", "tour of NVDA")
for said in OTHERS:
	assert W.wish(said) is None, (said, W.wish(said))
# What is said right after a layout was told, and during a tour: only then.
W.setState(told=True)
for said, do in (("more", W.MORE), ("tell me more", W.MORE), ("in detail", W.MORE), ("only the keys", W.KEYS), ("just the shortcuts", W.KEYS),
		("only the layout", W.LAYOUT), ("how are these related", W.RELATIONS), ("what changed", W.CHANGED),
		("more about the toolbar", W.REGION), ("what's in the status bar", W.REGION), ("more about it", W.MORE)):
	assert W.wish(said)["do"] == do, (said, W.wish(said))
assert W.wish("more about the toolbar")["subject"] == "toolbar"
assert W.wish("next") is None and W.wish("what's in the recycle bin") is None and W.wish("what time is it") is None
W.setState(told=False, touring=True)
for said, do in (("next", W.NEXT), ("next part", W.NEXT), ("go on", W.NEXT), ("go back", W.BACK), ("previous", W.BACK),
		("stop", W.STOP), ("that's enough", W.STOP), ("go to the status bar", W.REGION), ("more", W.MORE)):
	assert W.wish(said)["do"] == do, (said, W.wish(said))
W.setState(False, False)
assert W.state() == {"told": False, "touring": False}

# Not one request whose job is known, and none of the older evaluation sets, is taken by these words.
known = json.load(open(os.path.join(HERE, "known.json"), encoding="utf-8"))["jobs"]
taken = [text for texts in known.values() for text in texts if W.wish(text) is not None]
assert not taken, taken
OWN = ("requests-learn.json", "requests-learn2.json", "requests-learn3.json", "requests-learn4.json")
checked = 0
for path in sorted(glob.glob(os.path.join(HERE, "requests*.json"))):
	if os.path.basename(path).startswith(("requests-cmd", "requests-intent", "requests-mean")):
		continue  # sets that ask for every job on purpose (tests/test_intent.py)
	if os.path.basename(path) in OWN:
		continue
	texts = []

	def walk(found):
		"""Every request of a set, whatever its form: the sets differ in how they hold them."""
		if isinstance(found, dict):
			for key, value in found.items():
				if key in ("request", "text", "say", "said") and isinstance(value, str):
					texts.append(value)
				else:
					walk(value)
		elif isinstance(found, list):
			for value in found:
				walk(value)

	walk(json.load(open(path, encoding="utf-8")))
	assert texts, path
	checked += len(texts)
	assert not [text for text in texts if W.wish(text) is not None], (path, [text for text in texts if W.wish(text) is not None])
assert checked > 1000, checked


def score(name, read=lambda text: text):
	"""How many requests of one of the sets written for this plain code reads rightly: the job by whether the words
	are taken, and what they ask (do, and the mode where the set names one). read: what the words are first turned
	into (the third set is read as a request is, through claw/understand.py)."""
	items = json.load(open(os.path.join(HERE, name), encoding="utf-8"))["requests"]
	right, misses = 0, []
	for item in items:
		W.setState(told=item.get("state") == "told", touring=item.get("state") == "touring")
		got = W.wish(read(item["request"]))
		if W.JOB in item["expect"][0]:
			want = item["wish"]
			dos = want["do"] if isinstance(want["do"], list) else [want["do"]]
			fine = got is not None and got["do"] in dos and (not want.get("mode") or got["mode"] == want["mode"])
		else:
			fine = got is None
		right += fine
		if not fine:
			misses.append(item["request"])
	W.setState(False, False)
	return right, len(items), misses


# The development set, and the held-out set at its first run (2026-11-23): both written before the code, by the same
# hand on the same day, so this says that the rules do what their writer meant and little about other people's words.
LEAST = {"requests-learn.json": 64, "requests-learn2.json": 49}
for name, least in LEAST.items():
	right, of, misses = score(name)
	assert right >= least, f"{name}: {right} of {of} read rightly, before {least}"
# The third set, written in the owner's own style after his first request inside NVDA, "How is this window layed out?",
# went to look_up (2026-11-23): "layed out" is a spelling of understanding.md. Before that line 17 of its 22 requests
# for this job were read rightly; with it, at its first run, all 34 (every request for another job left alone).
from visionClaw.claw import understand
_grammar = understand.Grammar(None)
right, of, misses = score("requests-learn3.json", lambda text: _grammar.read(text).text)
assert right >= 34, f"requests-learn3.json: {right} of {of} read rightly, before 34"
assert W.wish(_grammar.read("How is this window layed out?").text)["do"] in (W.SAY, W.LEARN)
# The fourth set, written after "where is the Settings button" in Notepad was not taken (2026-11-23): a thing named with
# its kind last is a control of the window, whatever its name. Before, 4 of its 12 requests for this job were read
# rightly; with it, at its first run, all 21 (none of its 9 requests for other jobs taken).
right, of, misses = score("requests-learn4.json", lambda text: _grammar.read(text).text)
assert right >= 21, f"requests-learn4.json: {right} of {of} read rightly, before 21"
assert W.wish("where is the Settings button")["subject"] == "Settings button"
assert W.wish("where is the NVDA menu") is None and W.wish("where are my settings") is None and W.wish("where is my music") is None

# --- The things of a window ---

deep = L.spaceTrader()
byName = {(thing.role, thing.name): thing for thing in deep.things}
# What only holds other things is left out; what it held hangs on the nearest thing that is kept.
assert not any(thing.role in ("WINDOW", "PANE") for thing in deep.things)
assert byName[("BUTTON", "Save")].up == byName[("TOOLBAR", "")].id and byName[("LIST", "Cargo")].up is None
# The items of a list are counted and a few are named in memory; the cells of a table are its rows and columns; the
# column headers are kept. An object that is not showing is counted, not told.
cargo, market = byName[("LIST", "Cargo")], byName[("TABLE", "Market")]
assert cargo.items == 12 and cargo.sample == ["Ore", "Water", "Spice"] and not any(thing.role == "LISTITEM" for thing in deep.things)
assert (market.rows, market.columns) == (8, 4) and market.headers == ["Goods", "Price", "Stock", "Trend"]
assert deep.hidden == 1 and deep.texts == 1 and ("BUTTON", "Hidden") not in byName
# A place is kept as shares of the window, never as pixels.
assert byName[("BUTTON", "Save")].box == (0.23, 0.05, 0.33, 0.09), byName[("BUTTON", "Save")].box
assert W.share((10, 10, 20, 20), None) is None and W.share(None, L.WINDOW) is None and W.share((5, 5, 5, 9), L.WINDOW) is None
# Only structure: a Thing has no value, and what is written of it has none either; a state that says how it is now
# (focused, checked) is not written, one that says how it is built is.
assert "value" not in W.Thing.__slots__ and "description" not in W.Thing.__slots__
field = W.Thing(1, "EDITABLETEXT", "Password", "edit", states=["PROTECTED", "FOCUSED", "CHECKED", "MULTILINE"])
assert field.kept()["s"] == ["MULTILINE", "PROTECTED"] and "value" not in field.kept()
# What looks like a secret in a name is hidden before it is kept anywhere.
secret = W.Thing(2, "BUTTON", "Copy token ghp_abcdefghijklmnopqrstuvwxyz0123456789")
assert scrub.HIDDEN in secret.name and "ghp_" not in secret.name, secret.name
# From a picture: every thing says so, and a picture gives no shortcut and no holder.
quick = L.spaceTrader(W.QUICK)
assert all(thing.source == W.PICTURE and thing.up is None and not thing.shortcut for thing in quick.things)
assert [thing.roleText for thing in quick.things if thing.name == "Cargo"] == ["heading"]

# --- The parts of a window ---

parts = deep.regions()
assert [(part.strip, part.head.role if part.head else None) for part in parts] == [
	(W.TOP, "MENUBAR"), (W.TOP, "TOOLBAR"), (W.LEFT, "LIST"), (W.CENTRE, "TABLE"), (W.BOTTOM, None), (W.BOTTOM, "STATUSBAR")], [
	(part.strip, part.head.role if part.head else None) for part in parts]
assert [thing.name for thing in parts[1].things] == ["New Game", "Load", "Save"] and [thing.name for thing in parts[4].things] == ["Buy", "Sell"]
assert W.regionName(parts[4]) == "the buttons Buy and Sell" and W.regionName(parts[0]) == "the menu bar"
assert W.mainRegion(deep) is parts[3]
# A window of few things is one part, told in reading order.
few = W.Map("notepad", "Save changes?", {"cls": "#32770", "title": "save changes?"}, "dialog", W.DEEP, [
	W.Thing(1, "BUTTON", "Save", "button", box=(0.1, 0.7, 0.3, 0.9)), W.Thing(2, "BUTTON", "Don't save", "button", box=(0.4, 0.7, 0.6, 0.9)),
	W.Thing(3, "BUTTON", "Cancel", "button", box=(0.7, 0.7, 0.9, 0.9))])
assert [part.strip for part in few.regions()] == [W.WHOLE] and W.mainRegion(few) is None
assert "one part" in W.layoutText(few) and "Enter presses the default button" in W.overview(few)
# A named group of controls is a part of its own; where a place is, by its middle.
grouped = W.Map("app", "Options", {"cls": "c", "title": "options"}, "dialog", W.DEEP, [
	W.Thing(1, "GROUPING", "Sound", "grouping", box=(0.05, 0.3, 0.45, 0.7))] + [
	W.Thing(2 + at, "CHECKBOX", name, "check box", up=1, box=(0.06, 0.32 + at * 0.1, 0.4, 0.4 + at * 0.1)) for at, name in enumerate(("Beep", "Click", "Chime"))] + [
	W.Thing(10 + at, "BUTTON", name, "button", box=(0.5 + at * 0.1, 0.9, 0.58 + at * 0.1, 0.97)) for at, name in enumerate(("OK", "Cancel", "Apply", "Help", "Reset", "More"))])
assert [(part.strip, part.head.name if part.head else None) for part in grouped.regions()] == [(W.LEFT, "Sound"), (W.BOTTOM, None)]
assert W.stripOf((0.0, 0.0, 1.0, 0.05)) == W.TOP and W.stripOf((0.0, 0.95, 1.0, 1.0)) == W.BOTTOM
assert W.stripOf((0.0, 0.2, 0.2, 0.8)) == W.LEFT and W.stripOf((0.8, 0.2, 1.0, 0.8)) == W.RIGHT and W.stripOf((0.3, 0.2, 0.7, 0.8)) == W.CENTRE
assert W.stripOf(None) == W.CENTRE
# From a picture, the areas plain code found in it are the parts.
assert [(part.key, part.strip) for part in quick.regions()] == [("top", W.TOP), ("left", W.LEFT), ("main", W.CENTRE), ("bottom", W.BOTTOM)]

# --- Relations: each only where it was found ---

save = byName[("BUTTON", "Save")]
lines = W.relationLines(deep, save)
assert lines == ["It is inside the tool bar.", "It is the third of 3 buttons.", "Before it is the button Load."], lines
assert W.relationLines(deep, cargo) == ["It controls Market.", "Before it is the tool bar.", "After it is the table Market."], W.relationLines(deep, cargo)
assert W.placeInGroup(deep, byName[("MENUITEM", "Trade")]) == (2, 3)  # as NVDA says it
beside = W.neighbours(deep, market)
assert beside["left"] is cargo and "right" not in beside, beside
# Nothing is said of a relation that was not found: no label, no flow, no tab order.
said = " ".join(W.relationLines(deep, byName[("BUTTON", "Buy")]))
assert "label" not in said and "goes on" not in said and "Tab" not in said, said
assert "Tab usually" not in W.relationsText(deep) and "tab order" not in W.relationsText(deep).lower()

# --- What is said ---

overview = W.overview(deep)
for part in ("the window Space Trader of the program spacetrader, a game", "Deep look: 13 things NVDA knows in 6 parts",
		"a menu bar, 3 menu items: Game, Trade and Help", "the list Cargo, 12 items", "the table Market, 8 rows and 4 columns",
		"The main work is in the table Market", "It shows 6 shortcuts: Alt+G for Game, Alt+T for Trade, Alt+H for Help and 3 more.",
		"You are on the button New Game, in the tool bar.", "Say: tell me more"):
	assert part in overview, (part, overview)
assert "from the picture alone" in W.overview(quick) and "deep learn this window" in W.overview(quick)
assert W.keysText(quick).startswith("A picture does not show which shortcuts a program has.")
keys = W.keysText(deep, {"title": "NVDA+T", "focus": "NVDA+Tab", "status": "NVDA+End"})
for part in ("Space Trader shows 6 shortcuts.", "In the tool bar: Control+N, New Game; Control+L, Load; Control+S, Save.",
		"NVDA+T reads the window's title", "NVDA+End reads the status bar"):
	assert part in keys, (part, keys)
assert "NVDA+T" not in W.keysText(deep)  # a key of NVDA is said only as the running NVDA gave it
where = W.whereText(deep, "save button")
# A thing that is both before it and beside it is said once (inside NVDA on 2026-11-23, Notepad's Settings button: "Before it is the
# button User avatar. Left of it: the button User avatar.").
assert where.startswith("The button Save is in the tool bar, at the top. It is the third of 3 buttons. Before it, and left of it, is the button Load. Above it: the menu bar."), where
assert where.count("Load") == 1, where
assert where.endswith("Its own shortcut is Control+S.") and "Above it: the menu bar." in where, where
assert W.whereText(deep, "print button").startswith("VisionClaw found nothing called print button in what it learned of Space Trader.")
assert W.whereText(deep, "").startswith("You are on the button New Game, in the tool bar.")
near = W.nearText(deep, "market table")
assert near.startswith("Around the table Market. Before it, and left of it, is the list Cargo. Above it: the tool bar. Below it: the buttons Buy and Sell."), near
assert near.count("Cargo") == 1, near
assert W.nearText(deep, "load button") == ("Around the button Load, which is in the tool bar. Before it, and left of it, is the button New Game. "
	"After it, and right of it, is the button Save. Above it: the menu bar. Below it: the list Cargo."), W.nearText(deep, "load button")
assert W.nearText(deep, "load button", "after") == "Around the button Load, which is in the tool bar. After it is the button Save."
assert W.nearText(deep, "load button", "left of") == "Around the button Load, which is in the tool bar. Left of it: the button New Game."
assert "New: button Save. 12 things are as before." in W.changedText(L.before(), deep)
assert "nothing has changed" in W.changedText(L.spaceTrader(day="2026-11-01"), deep)
assert W.regionText(deep, W.regionAsked(deep, "toolbar")).startswith("At the top: a tool bar. Button New Game, shortcut Control+N.")
assert W.regionAsked(deep, "the list on the left").head is cargo and W.regionAsked(deep, "the bottom").strip == W.BOTTOM
assert W.regionAsked(deep, "the kitchen") is None
relations = W.relationsText(deep)
assert "The tool bar at the top holds 3 things: button New Game, button Load and button Save." in relations
assert "The list Cargo controls Market." in relations, relations
# A tour: part by part, back, to a part by its name, and its end said.
tour = W.Tour(deep)
assert tour.start().startswith("A tour of Space Trader, in 6 parts. Part 1 of 6, at the top: a menu bar.")
assert tour.next().startswith("Part 2 of 6") and tour.back().startswith("Part 1 of 6") and tour.back().startswith("This is the first part")
assert tour.goTo("status bar").startswith("Part 6 of 6") and tour.goTo("the kitchen") is None
assert tour.next() == "That was the last part of the tour. Say go back, or stop the tour."

# The ladder: the overview is short by design and says how many more there are; "more" leaves nothing out.
big = W.Map("bigapp", "Mixer", {"cls": "c", "title": "mixer"}, "window", W.DEEP, [W.Thing(1, "TOOLBAR", "Main", "tool bar", box=(0, 0, 1, 0.08))] + [
	W.Thing(2 + at, "BUTTON", f"Tool {at + 1}", "button", up=1, shortcut=f"Control+{at % 9 + 1}", box=(at * 0.02, 0.01, at * 0.02 + 0.018, 0.07)) for at in range(40)] + [
	W.Thing(50, "LIST", "Tracks", "list", box=(0, 0.1, 0.25, 0.9), items=60)] + [
	W.Thing(60 + at, "SLIDER", f"Fader {at + 1}", "slider", box=(0.3 + at % 10 * 0.06, 0.2 + at // 10 * 0.07, 0.35 + at % 10 * 0.06, 0.26 + at // 10 * 0.07)) for at in range(100)],
	asked=141, found=141)
short, long = W.overview(big), W.more(big)
assert len(big.telling()) == 142 and len(short) < 1100, len(short)
assert "Tool 1, Tool 2, Tool 3 and 37 more" in short and "and 37 more." in short, short
assert all(f"Fader {at + 1}," in long or f"Fader {at + 1}." in long for at in range(100)) and all(f"Tool {at + 1}," in long for at in range(40))
# A limit that was reached is said, never passed over.
limited = L.spaceTrader(asked=8, found=37, left=29)
assert "8 of 37 objects were asked one by one before a limit was reached; the other 29 are counted" in W.overview(limited)

# Every sentence keeps the rules for what the user hears, and every key in it is from a known source: NVDA's commands,
# the notes on Windows' keys, VisionClaw's own keys, and the shortcuts the window itself shows.
shown = {answercheck.keyOf(thing.shortcut) for found in (deep, big) for thing in found.things if thing.shortcut}
knownKeys = set(answercheck.knownKeys()) | shown
nvdaKeys = {"title": "NVDA+T", "focus": "NVDA+Tab", "status": "NVDA+End"}
SAID = []
for found in (deep, quick, few, grouped, big, limited):
	SAID += [W.overview(found), W.more(found), W.keysText(found, nvdaKeys), W.layoutText(found), W.relationsText(found),
		W.whereText(found, "save button"), W.whereText(found, ""), W.nearText(found, "ok button"), W.Tour(found).start(),
		W.changedText(found, found), W.scratchLine(found)]
SAID += [W.MOVE_WINDOW, W.MOVE_DIALOG, W.MOVE_PAGE, W.MOVE_PICTURE, W.LITTLE_KNOWN, W.HEAR_MORE, W.CURTAIN_TEXT, W.ASK_MODE,
	W.PRIVATE_TEXT.format(reason="a banking place")] + [lens.says for lens in W.LENSES]
for text in SAID:
	wrong = answercheck.problems(text, sources=(), known=knownKeys)
	assert not wrong, (wrong, text)
	assert "pixel" not in text.lower() and "[cut]" not in text and not re.search(r"\bcolou?r\b", text.lower()), text

# --- The file ---

folder = tempfile.mkdtemp()
layouts = W.Layouts(os.path.join(folder, W.FOLDER))
assert layouts.known(L.PROGRAM) == [] and layouts.read(L.ident(), L.PROGRAM) is None
written, note = layouts.keep(L.before())
assert written and note == "", note
text = open(layouts.path(L.PROGRAM), encoding="utf-8").read()
assert text.startswith("# How the windows of spacetrader are laid out\n\nVisionClaw writes this file") and "## Space Trader" in text
assert "- Learned: 2026-11-20, deep, NVDA 2026.3.1, VisionClaw test" in text and "### Parts" in text
assert "- Keys the program shows: Alt+G, Game; Alt+T, Trade; Alt+H, Help; Control+N, New Game; Control+L, Load." in text, text
assert '- [button] "Load", shortcut Control+L, in tool bar, after New Game [' in text, text
# The names of a list's items are said, never kept; nor is a plain text.
assert "Ore" not in text and "Spice" not in text and "- [text]" not in text
# Read back as written: the same things in the same parts, marked as from memory.
back = layouts.read(L.ident(), L.PROGRAM)
assert back.fromMemory and back.mode == W.DEEP and back.day == "2026-11-20" and back.title == "Space Trader"
assert [(t.role, t.name, t.up, t.shortcut, t.box) for t in back.things] == [
	(t.role, t.name, t.up, t.shortcut, t.box) for t in L.before().things if not t.text]
assert [part.key for part in back.regions()] == [part.key for part in L.before().regions()]
assert W.overview(back).startswith("This is the window Space Trader of the program spacetrader, a game. From what VisionClaw learned on 2026-11-20. Deep look")
assert layouts.known(L.PROGRAM) == [("Space Trader", "2026-11-20", W.DEEP, L.ident())]
# A quick look never takes the place of a deep one.
written, note = layouts.keep(L.spaceTrader(W.QUICK))
assert not written and note.startswith("A deep look at this window from 2026-11-20 is on file, and a quick look never takes its place"), note
assert layouts.read(L.ident(), L.PROGRAM).mode == W.DEEP
# A newer deep look takes the place of the older one, and what changed is told from the two.
written, note = layouts.keep(deep)
assert written and note == "It takes the place of the deep look from 2026-11-20.", note
assert "button Save" in W.changedText(back, layouts.read(L.ident(), L.PROGRAM))
# A second window of the program: its own part, and the first is left exactly as it was.
before = open(layouts.path(L.PROGRAM), encoding="utf-8").read()
few.program = L.PROGRAM
assert layouts.keep(few)[0] and [entry[0] for entry in layouts.known(L.PROGRAM)] == ["Space Trader", "Save changes?"]
after = open(layouts.path(L.PROGRAM), encoding="utf-8").read()
assert after.startswith(before.rstrip("\n")), "the first window's part must stay as it was"
# The user owns the file: a name they changed is read as changed, a line they deleted stays deleted, and what hung on
# a deleted line hangs on nothing that is gone.
lines = after.split("\n")
lines = [line.replace('"Load"', '"Open game"') for line in lines if '"New Game"' not in line and "- [tool bar]" not in line]
open(layouts.path(L.PROGRAM), "w", encoding="utf-8").write("\n".join(lines))
mine = layouts.read(L.ident(), L.PROGRAM)
names = [thing.name for thing in mine.things]
assert "Open game" in names and "Load" not in names and "New Game" not in names, names
assert not any(thing.role == "TOOLBAR" for thing in mine.things) and all(thing.up is None or mine.thing(thing.up) for thing in mine.things)
assert "Open game" in W.overview(mine)
# Learning the second window again leaves the user's changes to the first as they are.
assert layouts.keep(few)[0] and '"Open game"' in open(layouts.path(L.PROGRAM), encoding="utf-8").read()
# A quick look of a window that is not on file is kept, and replaced by a deep one later.
other = W.Layouts(os.path.join(folder, "other"))
assert other.keep(quick)[0] and other.read(L.ident(), L.PROGRAM).mode == W.QUICK
assert "- Not known: shortcuts, and what holds what: a picture does not show them." in open(other.path(L.PROGRAM), encoding="utf-8").read()
written, note = other.keep(deep)
assert written and note == "It takes the place of the quick look from 2026-11-23.", note
# A secret in a name never reaches the file.
leaky = W.Map("vault", "Keys", {"cls": "c", "title": "keys"}, "window", W.DEEP, [W.Thing(1, "BUTTON", "Copy password=hunter2secret!", "button")])
other.keep(leaky)
assert "hunter2secret" not in open(other.path("vault"), encoding="utf-8").read()
# Forgetting: one window, the whole file, every file.
assert layouts.forget(few.ident, L.PROGRAM) == 1 and [entry[0] for entry in layouts.known(L.PROGRAM)] == ["Space Trader"]
assert layouts.forget(None, L.PROGRAM) == 1 and layouts.known(L.PROGRAM) == [] and not os.path.exists(layouts.path(L.PROGRAM))
assert other.forgetAll() == 2 and layouts.forget(L.ident(), L.PROGRAM) == 0
# The file keeps a named number of windows; the oldest gives way, and that is said.
small = W.Layouts(os.path.join(folder, "small"))
old = W.MAX_WINDOWS
W.MAX_WINDOWS = 2
try:
	for at, day in enumerate(("2026-11-01", "2026-11-02", "2026-11-03")):
		written, note = small.keep(W.Map("p", f"Window {at}", {"cls": "c", "title": f"window {at}"}, "window", W.DEEP,
			[W.Thing(1, "BUTTON", "OK", "button")], day=day))
	assert note == "The file keeps 2 windows; the oldest, Window 0, gave way." and [e[0] for e in small.known("p")] == ["Window 1", "Window 2"], note
finally:
	W.MAX_WINDOWS = old

# What the user typed never reaches the file or the scratchpad line through a window's title or a tab's name. Found inside
# NVDA on 2026-11-23: Windows 11's Notepad calls an unsaved tab after its first line, so a deep look of the window
# "*hello. - Notepad" kept "hello." in the file's heading, its "What it is" line, the tab "hello.. Modified." and the
# scratchpad line. What is said at once still names it, as NVDA does.
typed = W.Map("notepad", "*hello. - Notepad", {"cls": "Notepad", "title": "* - notepad"}, "window", W.DEEP, [
	W.Thing(1, "TABCONTROL", "", "tab control", box=(0.03, 0.01, 0.3, 0.06)),
	W.Thing(2, "TAB", "hello.. Modified.", "tab", up=1, box=(0.04, 0.01, 0.25, 0.06)),
	W.Thing(3, "BUTTON", "Add New Tab", "button", up=1, box=(0.26, 0.02, 0.29, 0.06)),
	W.Thing(4, "MENUBAR", "", "menu bar", box=(0, 0.06, 0.14, 0.1)),
	W.Thing(5, "MENUITEM", "File", "menu item", up=4, shortcut="Alt, F", box=(0, 0.06, 0.04, 0.1)),
	W.Thing(6, "DOCUMENT", "Text editor", "document", box=(0, 0.11, 1, 0.95))], product="Microsoft.WindowsNotepad")
private = W.Layouts(os.path.join(folder, "typed"))
assert private.keep(typed)[0]
kept = open(private.path("notepad"), encoding="utf-8").read()
assert "hello" not in kept.lower(), kept
assert "## Notepad (the document's name left out)" in kept and '[tab] "the open document"' in kept, kept
assert '"File", shortcut Alt, F' in kept and '"Add New Tab"' in kept and '"Text editor"' in kept, kept
assert "hello" not in W.scratchLine(W.keptCopy(typed)).lower()
# The window learned now is not changed: what is said at once names the tab as NVDA does.
assert typed.title == "*hello. - Notepad" and "hello.. Modified." in W.overview(typed)
# Read back from the file, it is the same window (found by what tells it apart) and says nothing typed.
again = private.read(typed.ident, "notepad")
assert again is not None and "hello" not in W.overview(again).lower() and "Notepad (the document's name left out)" in W.overview(again)
# A saved document's name, a file name in a title of one part, and a page's own title are left out the same way; a
# dialog's title of one part and the names of tabs that are no document's stay as they are.
assert W.keptTitle("letter to my doctor.docx - Word", ["winword", "Microsoft Word"]) == "Word (the document's name left out)"
assert W.keptTitle("Report - Writer", ["soffice"]) == "Writer (the document's name left out)"
assert W.keptTitle("notes.txt", ["notepad"]) == "a document (the document's name left out)"
assert W.keptTitle("Save As", ["notepad"]) == "Save As" and W.keptTitle("NVDA Settings: General", ["nvda"]) == "NVDA Settings: General"
assert W.keptTitle("Inbox (3) - joshk@example.com - Gmail", ["mail.google.com"], page=True) == "Gmail (the rest of the page's title left out)"
tabs = W.Map("app", "Options", {"cls": "c", "title": "options"}, "dialog", W.DEEP, [
	W.Thing(1, "TAB", "General", "tab"), W.Thing(2, "TAB", "Advanced", "tab")])
assert [thing.name for thing in W.keptCopy(tabs).things] == ["General", "Advanced"] and W.keptCopy(tabs).title == "Options"
# Kept twice, nothing changes: a title that was left out once is not shortened again.
assert W.keptCopy(again).title == again.title
# On a web page only the kinds of control that take their name from the words inside them (links, buttons, headings,
# tabs, menu items and the like) are called by those words; a list, a region, a landmark or a status bar is not. Found
# inside NVDA on 2026-11-23: a deep look of the Claude app's page named three lists, the main landmark and a status bar
# after the chat's messages, and kept them in the file of layouts.
message = "• The window's title: in what is kept, the document's part of a title is left out"
assert W.nodeName({"role": "LIST", "text": message}, "LIST", page=True) == ""
assert W.nodeName({"role": "STATUSBAR", "text": "Claude finished the response"}, "STATUSBAR", page=True) == ""
assert W.nodeName({"role": "SECTION", "name": "", "text": "Use the up and down arrow keys"}, "SECTION", page=True) == ""
assert W.nodeName({"role": "REGION", "name": "Primary pane", "text": message}, "REGION", page=True) == "Primary pane"
assert W.nodeName({"role": "LINK", "text": "Pricing"}, "LINK", page=True) == "Pricing"
assert W.nodeName({"role": "BUTTON", "text": "Send message"}, "BUTTON", page=True) == "Send message"
assert W.nodeName({"role": "HEADING", "text": "Chat messages"}, "HEADING", page=True) == "Chat messages"
# A field never: what it holds is typed. Outside a page NVDA's own name only.
assert W.nodeName({"role": "EDITABLETEXT", "text": "my secret"}, "EDITABLETEXT", page=True) == ""
assert W.nodeName({"role": "LIST", "name": "Cargo", "text": "Ore Water"}, "LIST") == "Cargo"
assert W.nodeName({"role": "BUTTON", "text": "Save"}, "BUTTON") == ""
assert {"LINK", "BUTTON", "HEADING", "TAB", "MENUITEM", "CHECKBOX", "RADIOBUTTON"} <= W.NAME_FROM_CONTENT
assert not {"LIST", "STATUSBAR", "REGION", "LANDMARK", "GROUPING", "SECTION", "PARAGRAPH", "DOCUMENT", "EDITABLETEXT"} & W.NAME_FROM_CONTENT
objectRoles = set(json.load(open(os.path.join(os.path.dirname(HERE), "nvda_objects.json"), encoding="utf-8"))["roles"])
assert W.NAME_FROM_CONTENT <= objectRoles, W.NAME_FROM_CONTENT - objectRoles
# What is inside an item of a list, inside a scroll bar or inside a list's header is part of it, never a thing of its own.
# Found inside NVDA on 2026-11-23 in File Explorer's list of files: the four cells of each of 27 rows (edits named Name,
# Date modified, Type and Size) and the scroll bar's buttons were 121 things of the list. The names in a list's header,
# and else the names inside its first item, are its columns.
rows = [{"id": 1, "up": None, "role": "WINDOW", "name": "System32 - File Explorer"},
	{"id": 2, "up": 1, "role": "LIST", "name": "Items View", "box": (100, 130, 800, 970)},
	{"id": 3, "up": 2, "role": "SCROLLBAR", "name": "Vertical"},
	{"id": 4, "up": 3, "role": "BUTTON", "name": "Line up", "box": (790, 130, 800, 150)},
	{"id": 5, "up": 3, "role": "THUMB", "name": "Position"},
	{"id": 6, "up": 3, "role": "BUTTON", "name": "Page down"},
	{"id": 7, "up": 2, "role": "HEADER", "name": "Header"},
	{"id": 8, "up": 7, "role": "HEADERITEM", "name": "Name"},
	{"id": 9, "up": 8, "role": "SPLITBUTTON", "name": "Filter dropdown"},
	{"id": 10, "up": 7, "role": "HEADERITEM", "name": "Date modified"}]
for at in range(3):
	rows += [{"id": 20 + at * 3, "up": 2, "role": "LISTITEM", "name": f"file{at}.dll"},
		{"id": 21 + at * 3, "up": 20 + at * 3, "role": "EDITABLETEXT", "name": "Name", "states": ["READONLY"]},
		{"id": 22 + at * 3, "up": 20 + at * 3, "role": "EDITABLETEXT", "name": "Date modified", "states": ["READONLY"]}]
rows.append({"id": 40, "up": 1, "role": "BUTTON", "name": "Back"})
things, _texts, _hidden = W.fromObjects(rows, (0, 0, 1000, 1000))
assert [(thing.role, thing.name) for thing in things] == [("LIST", "Items View"), ("BUTTON", "Back")], [(t.role, t.name) for t in things]
assert things[0].items == 3 and things[0].headers == ["Name", "Date modified"] and things[0].sample == ["file0.dll", "file1.dll", "file2.dll"]
# Without a header, the names inside the first item are the columns; a list item with nothing inside adds none.
plain = [row for row in rows if row["id"] not in (7, 8, 9, 10)]
things, _texts, _hidden = W.fromObjects(plain, (0, 0, 1000, 1000))
assert things[0].headers == ["Name", "Date modified"] and len(things) == 2, [(t.role, t.name, t.headers) for t in things]
assert "with the columns Name and Date modified" in W.thingLine(W.Map("explorer", "Files", {"cls": "c", "title": "files"}, "window", W.DEEP, things), things[0])

# What goes to look_up, to the model that chooses, and on the program's scratchpad.
layouts.keep(deep)
passages = W.passageLines(layouts, L.PROGRAM)
assert passages and all(text.startswith("In the window Space Trader, learned on 2026-11-23 with a deep look: ") for _title, text in passages)
assert any("Keys the program shows: Alt+G, Game" in text for _title, text in passages) and not any("[{" in text for _title, text in passages)
assert W.GATE.search("where is the save button") and W.GATE.search("how is this window laid out") and W.GATE.search("which shortcuts does it have")
assert not W.GATE.search("what time is it") and not W.GATE.search("turn up the speech rate") and not W.GATE.search("read my email")
assert W.knownText(layouts.known(L.PROGRAM), L.PROGRAM, here=L.ident()) == (
	"VisionClaw has learned how 1 window of the program spacetrader is laid out (1 with a deep look), the one in front among them, on 2026-11-23.")
assert W.knownText(layouts.known(L.PROGRAM), L.PROGRAM, here={"cls": "x", "title": "y"}).endswith("but not the one in front.")
assert W.knownText([], L.PROGRAM) == ""
assert W.scratchLine(deep).startswith("VisionClaw learned how the window Space Trader is laid out (deep look, 2026-11-23): At the top: a menu bar")
assert W.storedText(True, "", deep) == "This is kept in VisionClaw's file of layouts for the program spacetrader."

# --- The lens of a kind of program ---

names = [lens.name for lens in W.LENSES]
for wanted in ("word processor", "text editor", "code editor", "spreadsheet", "chart", "music and audio", "math editor",
		"braille software", "game launcher", "game", "email", "chat", "file manager", "terminal", "media player", "installer",
		"pdf reader", "remote desktop", "system settings", "web page"):
	assert wanted in names, wanted
assert len(names) == len(set(names))
for lens in W.LENSES:
	# A lens names only programs that claw/apptypes.md has, kinds that are kinds of program, kinds of part NVDA has, and
	# questions that exist; and it holds no key of a program: the only keys in a lens are NVDA's own.
	assert all(program in scope.APPS for program in lens.programs), (lens.name, lens.programs)
	assert all(kind in scope.APP_TYPES for kind in lens.kinds), (lens.name, lens.kinds)
	roles = set(json.load(open(os.path.join(os.path.dirname(HERE), "nvda_objects.json"), encoding="utf-8"))["roles"])
	assert all(role in roles for role in lens.marks + lens.main), (lens.name, lens.marks, lens.main)
	assert lens.says and set(lens.questions) <= set(W.QUESTIONS) and lens.questions, lens.name
	assert all(key in answercheck.knownKeys() for key in answercheck.keysIn(lens.says)), (lens.name, lens.says)
	assert not re.search(r"\b(?:ctrl|control|alt|shift)\s*\+", lens.says, re.IGNORECASE), lens.says
# Chosen by plain code, the first that fits: a word in what was asked, the program's name, a word in its maker's name
# for it or the window's title, the kind of program, a kind of part the window has. None where nothing fits.
assert W.lensFor("excel").name == "spreadsheet" and W.lensFor("winword").name == "word processor"
assert W.lensFor("dbt", names="Duxbury Braille Translator").name == "braille software"
assert W.lensFor("whatever", names="BrailleBlaster - letter.bbx").name == "braille software"
assert W.lensFor("steam", kinds=("game launcher",)).name == "game launcher" and W.lensFor("x", kinds=("game",)).name == "game"
assert W.lensFor("reaper", kinds=("music software",)).name == "music and audio"
assert W.lensFor("x", kinds=("browser",)).name == "web page" and W.lensFor("x", roles=("CHART", "BUTTON")).name == "chart"
assert W.lensFor("excel", asked="learn the chart in this window").name == "chart"  # what the user asked comes first
assert W.lensFor("unknownapp", names="Untitled", roles=("BUTTON",)) is None
# The user's own lenses win by their name, and are read again when the file changes.
own = os.path.join(folder, "lenses.md")
open(own, "w", encoding="utf-8").write(
	"| Lens | Programs | Kinds | Words | Marks | Main | Looks for | Questions | Says |\n|---|---|---|---|---|---|---|---|---|\n"
	"| game | | game | game | | LIST | start | 1, 6 | My own sentence about games. |\n")
table = W.LensTable(own)
assert W.lensFor("x", kinds=("game",), table=table).says == "My own sentence about games." and len(table.all()) == len(W.LENSES)
# What a lens does: the main part, what to point out, and its sentence in the overview.
sheet = W.Map("excel", "Book1 - Excel", {"cls": "XLMAIN", "title": "* - excel"}, "window", W.DEEP, [
	W.Thing(1, "EDITABLETEXT", "Name Box", "edit", box=(0, 0.1, 0.1, 0.14)), W.Thing(2, "EDITABLETEXT", "Formula Bar", "edit", box=(0.12, 0.1, 1, 0.14)),
	W.Thing(3, "TABLE", "Sheet1", "table", box=(0, 0.2, 1, 0.9), rows=20, columns=6), W.Thing(4, "TABCONTROL", "", "tab control", box=(0, 0.9, 0.5, 0.95)),
	W.Thing(5, "TAB", "Sheet1", "tab", up=4, box=(0, 0.9, 0.1, 0.95)), W.Thing(6, "TOOLBAR", "Ribbon", "tool bar", box=(0, 0, 1, 0.09))] + [
	W.Thing(10 + at, "BUTTON", f"B{at}", "button", up=6, box=(at * 0.05, 0.01, at * 0.05 + 0.04, 0.08)) for at in range(6)],
	lens=W.lensFor("excel"))
assert W.regionName(W.mainRegion(sheet)) == "the table Sheet1"
assert [thing.name for thing in W.lookedFor(sheet)] == ["Name Box", "Formula Bar"], [t.name for t in W.lookedFor(sheet)]
assert "The cells are a table of rows and columns" in W.overview(sheet)
assert "Of what a spreadsheet usually has, this window has: edit Name Box and edit Formula Bar." in W.more(sheet)

# --- The small questions, and the check of each answer ---

for system in (W.REGION_SYSTEM, W.KIND_SYSTEM, W.CHOICE_SYSTEM, W.CHART_SYSTEM):
	# No example anywhere, no model's role named, and written for someone who cannot see.
	assert not re.search(r"\b(?:for example|e\.g\.|such as|like this|example)\b", system, re.IGNORECASE), system
	assert not re.search(r"\b(?:vision model|coder model|both models)\b", system, re.IGNORECASE) and "blind person" in system
assert W.REGION_SCHEMA["properties"]["parts"]["maxItems"] == W.MAX_PARTS_ASKED
assert W.REGION_SCHEMA["properties"]["parts"]["items"]["properties"]["kind"]["enum"] == list(W.PART_KINDS)
assert all(W.PICTURE_KINDS[kind] in roles for kind in W.PICTURE_KINDS)
assert W.choiceSchema(["the list", "the table"])["properties"]["choice"]["enum"] == ["the list", "the table", W.NONE]
assert W.choiceSchema(["a", "b"], none=False)["properties"]["choice"]["enum"] == ["a", "b"]
# What plain code already knows is put into the question as plain sentences.
question = W.regionQuestion(quick, "at the top", ["Game", "Trade", "Help"], ["New Game"])
assert question == ("The program is spacetrader, a game. The window is called Space Trader. This part is at the top of the window. "
	"Words read in it by plain code: Game; Trade; Help. The screen reader names these things in it: New Game. "
	"Which parts of the user interface does this picture show?"), question
assert "The things around it are: Load; Save." in W.kindQuestion(quick, ["Load", "Save"])
assert "these parts: the top; the centre." in W.mainQuestion(quick, ["the top", "the centre"])
# A name that was read in the picture is certain; a short one that was not is a guess and said as one; a long one that
# was not is dropped; a kind that was not offered is dropped; the same part twice is kept once.
answer = {"parts": [
	{"kind": "menu bar", "name": "Game Trade Help"}, {"kind": "toolbar", "name": ""}, {"kind": "button", "name": "Launch"},
	{"kind": "button", "name": "A long sentence that nobody read there"}, {"kind": "spaceship", "name": "Game"},
	{"kind": "menu bar", "name": "Game Trade Help"}, {"kind": "list", "name": "none"}]}
parts = W.checkedParts(answer, ["Game", "Trade", "Help", "New Game"])
assert [(part.kind, part.name, part.guess) for part in parts] == [
	("menu bar", "Game Trade Help", False), ("toolbar", "", False), ("button", "Launch", True), ("button", "", False), ("list", "", False)], [
	(part.kind, part.name, part.guess) for part in parts]
assert W.checkedParts("nonsense") == [] and W.checkedParts({"parts": "x"}) == []
quick.parts = {"top": parts}
# What the model named is put together by kind: a part that holds things once, controls of one kind counted.
assert "At the top, from the picture: a menu bar with Game Trade Help; a toolbar; 2 buttons: probably Launch; a list." in W.overview(quick), W.overview(quick)
# A model names a part that holds things once for each word it sees in it, and puts semicolons between words: plain
# code makes one part of them, with the words together (Qwen3.5 9B, tests/live_windowlearn.py, 2026-11-23).
many = W.checkedParts({"parts": [{"kind": "chart", "name": "Sales 2026"}, {"kind": "chart", "name": "January"}, {"kind": "chart", "name": "120"},
	{"kind": "menu bar", "name": "File; Edit; View"}, {"kind": "button", "name": "OK"}, {"kind": "button", "name": "Cancel"}]},
	["Sales 2026", "January", "120", "File", "Edit", "View", "OK", "Cancel"])
assert W.partsText(many) == "a chart with Sales 2026, January and 120; a menu bar with File Edit View; 2 buttons: OK and Cancel", W.partsText(many)
# A name that ends in the words of its own kind loses them, and is then held against what was read (Qwen3.5 2B).
kinded = W.checkedParts({"parts": [{"kind": "menu bar", "name": "File menu bar"}, {"kind": "menu bar", "name": "Edit menu bar"},
	{"kind": "list", "name": "list of items"}, {"kind": "button", "name": "Save button"}]}, ["File", "Edit", "Save"])
assert [(part.kind, part.name, part.guess) for part in kinded] == [("menu bar", "File", False), ("menu bar", "Edit", False),
	("list", "", False), ("button", "Save", False)], [(part.kind, part.name, part.guess) for part in kinded]
assert W.partsText(kinded) == "a menu bar with File and Edit; a list; a button Save"
assert W.checkedKind({"kind": "button", "name": "Save"}, ["Save"], ["Load"]) == ("button", "Save", False)
assert W.checkedKind({"kind": "button", "name": "Load"}, ["Load"], ["Load"]) == ("button", "", False)  # it copied a neighbour
assert W.checkedKind({"kind": "starship", "name": "x"}) is None
# A name that is only the word for a kind names nothing (found inside NVDA on 2026-11-25: "a button called edit field").
assert W.checkedKind({"kind": "button", "name": "edit field"}) == ("button", "", False), W.checkedKind({"kind": "button", "name": "edit field"})
assert W.checkedKind({"kind": "button", "name": "Icon"}) == ("button", "", False)
assert W.checkedChoice({"choice": "the list"}, ["the list", "the table"]) == "the list"
assert W.checkedChoice({"choice": W.NONE}, ["the list"]) == "" and W.checkedChoice({"choice": "the moon"}, ["the list"]) == ""
# A chart: one question at a time; a word or number plain code did not read is said to be read by eye.
assert [what for what, _question, _form in W.chartQuestions()] == ["kind", "title", "across", "up", "series", "highest", "lowest", "trend"]
assert W.checkedText({"text": "Sales 2026"}, ["Sales", "2026"]) == ("Sales 2026", True)
assert W.checkedText({"text": "4,200 in March"}, ["Sales"]) == ("4,200 in March", False) and W.checkedText({"text": "none"}) == ("", False)
charted = L.spaceTrader(chart={"kind": "bar", "title": ("Sales 2026", True), "highest": ("4,200 in March", False), "trend": "rising"})
said = " ".join(W.chartLines(charted))
assert "a bar chart, as a model sees it, which can be wrong" in said and "Its title is Sales 2026." in said
assert "The highest value: 4,200 in March, read by eye and not confirmed." in said and "better read in the table" in said, said
assert W.gameLines(W.Map("g", "Race", {}, "window", W.QUICK, [W.Thing(1, "STATICTEXT", "Lap 2", "text")], game="a menu")) == [
	"The picture shows a menu, as a model sees it. Nothing was pressed."]
# The very smallest models only choose among what plain code found; they are never asked to name what a picture shows.
assert W.mayName({"suggest": True}) and not W.mayName({"suggest": False}) and not W.mayName(None)

# The questions are asked through one callable, so that the add-on and the live test run the same code. Here a
# scripted one: each question is one small form, in order, each only where the lens of the kind of program asks for it.
asked = []


def scripted(system, question, form, maxTokens, box=None):
	asked.append((system, question, sorted(form["properties"]), box))
	if system == W.REGION_SYSTEM:
		return {"parts": [{"kind": "menu bar", "name": "Game Trade Help"}]} if "at the top" in question else {"parts": []}
	if system == W.CHOICE_SYSTEM and "choice" in form["properties"]:
		return {"choice": "the part in the centre"}
	if system == W.CHOICE_SYSTEM:
		return {"shows": "a menu"}
	if system == W.CHART_SYSTEM:
		return {"kind": "bar", "trend": "rising", "text": "Sales 2026"}
	if system == W.KIND_SYSTEM:
		return {"kind": "button", "name": "Refresh"}
	return None


seen = L.spaceTrader(W.QUICK)
seen.lens = W.lensFor(L.PROGRAM, ("game",))
told = []
W.askPicture(seen, scripted, True, "", told.append)
# Whether a game's picture shows a menu is plain code's where the words read in it are a menu's entries: no model is asked.
# Question 2 (2026-11-24): the one mark of the picture whose kind plain code could not tell is asked about alone, after
# question 1, with a part of the picture around it; its name was read nowhere, so it is kept as a guess.
assert [pair[0] for pair in asked] == [W.REGION_SYSTEM] * 4 + [W.KIND_SYSTEM, W.CHOICE_SYSTEM], [pair[0][:30] for pair in asked]
mark = [thing for thing in seen.things if thing.source == W.PICTURE and thing.box == (0.9, 0.2, 0.96, 0.26)][0]
assert (mark.role, mark.roleText, mark.name, mark.guess) == ("BUTTON", "button", "Refresh", True), (mark.role, mark.name)
assert asked[4][3] == W.kindBox((0.9, 0.2, 0.96, 0.26)) and "The things around it are:" in asked[4][1], asked[4]
assert W.kindBox((0.9, 0.2, 0.96, 0.26)) == (0.84, 0.14, 1.0, 0.32), W.kindBox((0.9, 0.2, 0.96, 0.26))
assert W.menuShown(seen) and not W.menuShown(W.Map("g", "Play", {}, "window", W.QUICK, [W.Thing(1, "STATICTEXT", "Score 120", "text", source=W.PICTURE)]))
assert "nothing was pressed. The picture shows a menu: its entries are New Game, Load and Save." in W.overview(seen), W.overview(seen)
assert "The main work is in the part in the centre." in W.overview(seen)
assert asked[0][3] == seen.regions()[0].box and asked[5][3] is None  # a part of the picture for a part, all of it for a choice
assert [(part.kind, part.name) for part in seen.parts["top"]] == [("menu bar", "Game Trade Help")] and seen.main == "main" and seen.game == "a menu"
assert told == ["looked at the part at the top and names: menu bar Game Trade Help.",
	"takes a thing on the right that plain code could not sort to be a button called Refresh (a guess).",
	"takes the main work to be in the part in the centre."], told
# A kind that says no more than plain code knew, an answer that is not one of the kinds offered, and a name that copies
# a thing around it change nothing; one of the very smallest models is never asked (below).
for answer in ({"kind": "picture", "name": ""}, {"kind": "spaceship", "name": "x"}, None):
	again = L.spaceTrader(W.QUICK)
	assert W.askKinds(again, lambda *args, answer=answer: answer) == 1
	assert [(thing.role, thing.name) for thing in W.unsorted(again)] == [("GRAPHIC", "")], answer
assert W.sheetText(seen) == "- at the top: menu bar Game Trade Help"
# A part whose long name was read nowhere in the picture is kept without its name, and said as one whose name could not
# be read, never as its kind with nothing after it: found inside NVDA on 2026-12-01 in Pinball Star, "...; button Badges
# (a guess); button."
heard = []
W.askRegions(L.spaceTrader(W.QUICK), lambda system, question, form, maxTokens, box=None: {"parts": [
	{"kind": "button", "name": "Play"}, {"kind": "button", "name": "Custom game themes and card backs"}]}
	if "at the top" in question else {"parts": []}, heard.append)
assert heard == ["looked at the part at the top and names: button Play (a guess); a button whose name could not be read."], heard
# One of the very smallest models is not asked to name what a picture shows: only the choices are put to it.
del asked[:]
small = L.spaceTrader(W.QUICK)
small.lens = W.lensFor(L.PROGRAM, ("game",))
W.askPicture(small, scripted, False, "")
assert [pair[0] for pair in asked] == [W.CHOICE_SYSTEM] and not small.parts and small.main == "main" and small.game == "a menu"
assert W.unsorted(small) and W.unsorted(small)[0].role == "GRAPHIC"
# Where the words are no menu's entries, the model is asked, with the words read in the picture given to it.
del asked[:]
playing = W.Map("g", "Race", {"cls": "c", "title": "race"}, "window", W.QUICK, [
	W.Thing(1, "STATICTEXT", "Lap 2 of 3", "text", source=W.PICTURE, box=(0.1, 0.1, 0.3, 0.15))], kinds=("game",))
assert W.askGame(playing, scripted) == "a menu" and "Words read in it by plain code: Lap 2 of 3." in asked[-1][1], asked
# A model that cannot be asked (None) leaves what plain code found, and the other questions go on.
blank = L.spaceTrader(W.QUICK)
W.askPicture(blank, lambda *args: None, True, "")
assert not blank.parts and not blank.main and "Quick look, from the picture alone" in W.overview(blank)
# A chart: asked where the user's words name one and the lens allows it; where the window has a table, it is named as
# the place to read exact numbers.
del asked[:]
charted = L.spaceTrader()
charted.lens = W.lensFor("excel")
assert W.wantsChart(charted, "learn the chart in this window") and not W.wantsChart(charted, "learn this window")
W.askChart(charted, scripted, None, True, ["Sales", "2026"])
assert len(asked) == 8 and charted.chart["kind"] == "bar" and charted.chart["title"] == ("Sales 2026", True) and charted.chart["trend"] == "rising"
assert "Exact numbers are better read in the table Market of this window, which NVDA reads cell by cell." in " ".join(W.chartLines(charted))
# The most useful thing to try first, with why, by plain code (claw/placing.helpful); nothing is said where nothing
# tells more than the order.
dialog = W.Map("app", "Save changes?", {"cls": "#32770", "title": "save changes?"}, "dialog", W.DEEP, [
	W.Thing(1, "BUTTON", "Don't save", "button"), W.Thing(2, "BUTTON", "Save", "button", states=["DEFAULT"]), W.Thing(3, "BUTTON", "Cancel", "button")])
assert W.firstTry(dialog) == "The most useful thing to try first is probably the button Save: the program marks it as the current or default one."
assert W.firstTry(dialog) in W.more(dialog) and W.firstTry(W.Map("app", "X", {}, "window", W.DEEP, [W.Thing(1, "BUTTON", "Alpha", "button")])) == ""
assert not answercheck.problems(W.more(dialog), known=knownKeys)

# --- The lesser record, things without a place, and NVDA's words for its kinds ---

# What NVDA calls each kind in English, held against what was read from NVDA's source (tests/nvda_objects.json).
nvdaWords = json.load(open(os.path.join(os.path.dirname(HERE), "nvda_objects.json"), encoding="utf-8"))["roleWords"]
for role, word in nvdaWords.items():
	assert W.roleWord(role) == word, (role, W.roleWord(role), word)
assert W.roleWord("TOOLBAR") == "tool bar" and W.roleWord("EDITABLETEXT") == "edit" and W.roleWord(None) == "unknown"
# The lesser record that the accessibility inspection leaves: kinds, names and what holds what, without places and
# without shortcuts. Its parts are told in their order, and no place is said, because none is known.
raw = [dict(item) for item in L.raw()]
for item in raw:
	item.pop("box", None)
	item.pop("shortcut", None)
things, texts, hidden = W.fromObjects(raw, None)
lesser = W.Map(L.PROGRAM, L.TITLE, L.ident(), "window", W.DEEP, things, light=W.INSPECTED, day="2026-11-21")
assert lesser.look() == W.LIGHT and all(part.strip == W.FLOW for part in lesser.regions())
said = W.overview(lesser)
assert "A light look, from the accessibility inspection, which read kinds, names and what holds what, without places and without shortcuts" in said
assert "A menu bar, 3 menu items: Game, Trade and Help." in said and "At the top" not in said and "In the centre" not in said, said
assert "here in their order" in W.layoutText(lesser) and "Where they are on the screen is not known from this look." in W.layoutText(lesser)
assert W.whereText(lesser, "save button").startswith("The button Save is in the tool bar, in the window."), W.whereText(lesser, "save button")
assert not answercheck.problems(said, known=knownKeys) and not answercheck.problems(W.layoutText(lesser), known=knownKeys)
# In the file it is a light look; a quick or a deep look takes its place, and it takes the place of neither.
ranks = W.Layouts(os.path.join(folder, "ranks"))
written, note = ranks.keep(lesser)
assert written and "- Learned: 2026-11-21, light, " in open(ranks.path(L.PROGRAM), encoding="utf-8").read()
assert "- Not known: where things are, and their shortcuts: the accessibility inspection does not read them." in open(ranks.path(L.PROGRAM), encoding="utf-8").read()
back = ranks.read(L.ident(), L.PROGRAM)
assert back.light == W.INSPECTED and back.look() == W.LIGHT and ranks.known(L.PROGRAM)[0][2] == W.LIGHT
written, note = ranks.keep(quick)
assert written and note == "It takes the place of the light look from the accessibility inspection from 2026-11-21.", note
written, note = ranks.keep(lesser)
assert not written and note.startswith("A quick look at this window from 2026-11-23 is on file, and a light look never takes its place"), note
assert ranks.keep(deep)[0] and not ranks.keep(lesser)[0] and not ranks.keep(quick)[0] and ranks.read(L.ident(), L.PROGRAM).mode == W.DEEP
assert W.knownText([("A", "2026-11-21", W.LIGHT, {"cls": "c", "title": "a"}), ("B", "2026-11-22", W.DEEP, {"cls": "c", "title": "b"})], "p") == (
	"VisionClaw has learned how 2 windows of the program p are laid out (1 with a deep look, 1 with a light look from the accessibility inspection).")
# A look at what NVDA knows now, for a question about one thing: said to be that, and never the window learned.
glance = L.spaceTrader(light=W.NOW)
assert "From what NVDA knows now, not asked in depth and not kept: 13 things" in W.overview(glance)
# A web page is longer than what shows: its parts are told in their order, with NVDA's own keys for browse mode.
page = W.Map("chrome", "Orders", {"page": "/orders"}, "page", W.DEEP, [
	W.Thing(1, "LANDMARK", "navigation Main", "landmark"), W.Thing(2, "LINK", "Home", "link", up=1), W.Thing(3, "LINK", "Orders", "link", up=1),
	W.Thing(4, "LANDMARK", "main", "landmark"), W.Thing(5, "EDITABLETEXT", "Search orders", "edit", up=4), W.Thing(6, "BUTTON", "Search", "button", up=4),
	W.Thing(7, "TABLE", "Your orders", "table", up=4, rows=12, columns=5)] + [W.Thing(10 + at, "LINK", f"Order {at}", "link") for at in range(6)],
	site="shop.example", browse=True)
said = W.overview(page)
assert said.startswith("This is the page Orders on the website shop.example.") and "NVDA+Space switches between the two at any time." in said, said
assert all(part.strip == W.FLOW for part in page.regions()) and "A page is longer than what shows" in W.layoutText(page)
assert not answercheck.problems(said, known=knownKeys)

# --- Wired in: the planner, the notes, the instructions for answers, the offer, the skills ---

from visionClaw.claw import knowledge, lookup, offers, planner, prompts  # noqa: E402
from visionClaw.claw.skills import Skills  # noqa: E402

# Plain code decides the job before any model; one job told in clauses is kept whole; a how-question about the feature
# is looked up; the older jobs keep what was theirs.
for request, job in (("deep learn this window", W.JOB), ("how is this window laid out", W.JOB), ("where is the save button", W.JOB),
		("what are the keys of this window", W.JOB), ("give me a tour of this window", W.JOB),
		("learn this window", "program_access"), ("learn this window too", "program_access"), ("learn about this program", "learn_app"),
		("what is the focused control", "about_focus"), ("explore this page", "explore_page"), ("check the layout of this document", "check_layout"),
		("how do i learn a window with visionclaw", "explain_keys"), ("forget what you learned about this windows layout", W.JOB),
		(offers.ASK_LAYOUT, W.JOB), (offers.ASK_DEEP, W.JOB)):
	assert planner.hint(request) == job, (request, planner.hint(request))
assert W.JOB in planner._SURE and W.JOB in planner._WHOLE and W.JOB in planner._ANSWERS and planner._NEEDS[W.JOB] is W.wish
assert planner.RECIPES[W.JOB][2] == (W.TOOL,)
assert planner.split(None, None, "just look at this window and tell me how its laid out") == ["just look at this window and tell me how its laid out"]
assert planner.split(None, None, "query every object in this window and tell me how they relate") == ["query every object in this window and tell me how they relate"]
# A thing that was asked for by name and is not in what was learned: the question is looked up, as any question is.
assert planning.unanswered("VisionClaw found nothing called print button in what it learned of Space Trader.")
assert planning.nextWay("where is the print button", {W.JOB}, {W.JOB, "nvda_question", "describe"}) == "nvda_question"
# The notes are asked only where a question names learning a window's layout, a quick or deep look, or a tour.
gate = lookup.NOTES["visionclaw-layout"][2]
for question in ("what is a deep look", "how do I learn how a window is laid out", "what is the quick look", "how do I take a tour of a window"):
	assert gate.search(question), question
for question in ("how do I read the title", "what time is it", "how do I press a button", "make NVDA speak faster"):
	assert not gate.search(question), question
assert "visionclaw-layout" in knowledge.ONLY_FOR and not knowledge.ONLY_FOR["visionclaw-layout"].search("write an add-on that beeps on a button")
note = open(os.path.join(os.path.dirname(lookup.__file__), "knowledge", "visionclaw-layout.md"), encoding="utf-8").read()
sections = [section for section in re.split(r"^## ", note, flags=re.M)[1:]]
assert len(sections) >= 12 and all(len(section.split("\n", 1)[1].strip()) <= 420 for section in sections), [
	(section.split("\n")[0], len(section.split("\n", 1)[1].strip())) for section in sections if len(section.split("\n", 1)[1].strip()) > 420]
assert not answercheck.problems(re.sub(r"^## ", "", note.split("-->", 1)[1], flags=re.M).replace("# VisionClaw", "VisionClaw"), known=knownKeys)
# An answer worded from the lines of the file is told what they are; the part can be rewritten by the user.
found = "From what VisionClaw learned about how the program spacetrader is laid out: In the window Space Trader, learned on 2026-11-23 ..."
assert "layoutHelp" in prompts.aboutFound(found) and prompts.LAYOUT_HELP in prompts.speaking("Answer.", found)
assert "layoutHelp" in prompts.PARTS and prompts.DEFAULTS["layoutHelp"] == prompts.LAYOUT_HELP
assert "layoutHelp" not in prompts.aboutFound("From what VisionClaw learned about the windows of the program x: ...")
assert not re.search(r"\b(?:for example|e\.g\.|such as)\b", prompts.LAYOUT_HELP) and "model" not in prompts.LAYOUT_HELP.lower().replace("models", "")
# The offer is said once, only after an answer that looked at a window whose layout is known not to be learned.
once = offers.Offers(os.path.join(folder, "offered.json"))
assert once.next("describe this window", ["describe"], {"layout": None}) == "" and once.next("describe this window", ["describe"], {}) == ""
assert once.next("describe this window", ["describe"], {"layout": True}) == ""
said = once.next("describe this window", ["describe"], {"layout": False})
assert said == offers.SENTENCES[offers.LAYOUT] and said.startswith("This is said once: ") and offers.ASK_LAYOUT in said and offers.ASK_DEEP in said
assert once.next("what is the focused control", ["about_focus"], {"layout": False}) == "", "it is said once"
assert not answercheck.problems(said, known=knownKeys)
# The eight skills: each is text for the new job, stays where the user is, and is chosen by words that ask for it.
skills = Skills(os.path.join(folder, "noskills"))
slugs = {skill.slug: skill for skill in skills.all()}
for slug in ("learn-a-window-quick-or-deep", "understand-a-program-by-its-layout", "learn-a-chart", "learn-a-spreadsheet",
		"learn-a-music-or-audio-program", "learn-a-braille-program", "learn-a-game-menu", "learn-a-web-app"):
	skill = slugs[slug]
	assert W.JOB in skill.uses and skill.lands == "stay" and "errors" in skill.log and not skill.steps, slug
for request, slug in (("deep learn this window", "learn-a-window-quick-or-deep"), ("how is this window laid out", "understand-a-program-by-its-layout"),
		("learn this chart", "learn-a-chart"), ("how is this spreadsheet laid out", "learn-a-spreadsheet"),
		("where is the transport", "learn-a-music-or-audio-program"), ("how is Duxbury laid out", "learn-a-braille-program"),
		("learn this game's menu", "learn-a-game-menu"), ("how is this web app laid out", "learn-a-web-app")):
	chosen = [skill.slug for skill in skills.choose(request)]
	assert slug in chosen, (request, chosen)

# A menu of the menu bar opened to be read (2026-11-24): only where the words ask to read what is in one menu by its
# name; opening and clicking stay other jobs, and Windows' and NVDA's own menus are none of this.
for said, subject in (("what's in the Trade menu", "trade"), ("read me the File menu in this window", "file"),
		("What is on the Edit menu?", "edit"), ("list the items of the View menu", "view"), ("learn the Tools menu", "tools"),
		("tell me what's under the Help menu of this program", "help")):
	found = W.wish(said)
	assert found and found["do"] == W.MENU and found["subject"] == subject, (said, found)
for said in ("open the file menu", "click the Edit menu", "what's in the start menu", "what is in the NVDA menu",
		"what is in the context menu", "read the menu", "how do I open the file menu", "what's in the main menu",
		"what's in the menu bar"):
	assert (W.wish(said) or {}).get("do") != W.MENU, (said, W.wish(said))
# Right after a layout was told, "what's in the Trade menu" still opens that menu to read it.
W.setState(told=True)
assert W.wish("what's in the Trade menu")["do"] == W.MENU
W.setState(told=False, touring=False)
assert W.menuIndex("trade", ["Game", "&Trade", "Help"]) == 1 and W.menuIndex("ship", ["Game", "Trade"]) is None
entries = [{"role": "MENUITEM", "name": "Buy", "shortcut": "Ctrl+B", "states": []},
	{"role": "SEPARATOR", "name": "", "shortcut": "", "states": []},
	{"role": "MENUITEM", "name": "Prices", "shortcut": "", "states": ["HASPOPUP"]},
	{"role": "CHECKMENUITEM", "name": "Auto trade", "shortcut": "", "states": ["CHECKABLE", "CHECKED"]},
	{"role": "MENUITEM", "name": "Sell all", "shortcut": "", "states": ["UNAVAILABLE"]}]
said = W.menuText("Trade", entries, True)
assert said == ("The Trade menu has 4 items: Buy, Ctrl+B; Prices, which opens a submenu; Auto trade, checked; and Sell "
	"all, unavailable. It was opened only to be read, and Escape closed it."), said
assert W.menuText("Trade", entries[:1], False).endswith(
	"VisionClaw pressed Escape, but NVDA's focus is still in a menu: press Escape to close it."), W.menuText("Trade", entries[:1], False)
assert W.menuText("Trade", [], True).startswith("The Trade menu opened, but NVDA was told none of its items.")
assert W.noMenuText("ship", ["Game", "Trade", "Help"]) == (
	"This window's menu bar has no menu called ship. Its menus are Game, Trade and Help.")
assert "no menu bar NVDA can read" in W.noMenuText("ship", [])
# A Windows 11 menu's access key and shortcut come in one string from NVDA ("Alt, N Ctrl+N", read inside NVDA on
# 2026-11-25 in Notepad): said with the shortcut first. On the code before it: "New tab, Alt, N Ctrl+N".
assert W.entryText({"role": "MENUITEM", "name": "New tab", "shortcut": "Alt, N Ctrl+N"}) == "New tab, Ctrl+N, access key N"
assert W.entryText({"role": "MENUITEM", "name": "Recent", "shortcut": "Alt, R"}) == "Recent, access key R"
assert W.entryText({"role": "MENUITEM", "name": "Buy", "shortcut": "Ctrl+B"}) == "Buy, Ctrl+B"
# A menu opened for a click, said from NVDA's focus afterwards.
assert W.openedMenuText("&File", {"role": "MENUITEM", "name": "New tab", "shortcut": "Alt, N Ctrl+N"}) == (
	"The File menu is open; the focus is on New tab, Ctrl+N, access key N. The arrow keys move through it, Enter "
	"chooses an item, and Escape closes it.")
assert W.openedMenuText("File", None).startswith("File was pressed with its own action, but NVDA's focus is not in a menu")
# The lines of a learned layout a step is given: only things whose whole name the step's own words say, never a guess,
# never what was typed (2026-11-24; given only while worksheet.LAYOUT_ON, which is off until measured).
lines = W.stepLines(L.spaceTrader(), "Click the Save button")
assert len(lines) == 1 and lines[0].startswith("In the layout VisionClaw learned of Space Trader on 2026-11-23: [button] \"Save\"") and (
	"shortcut Control+S" in lines[0] and "{" not in lines[0]), lines
assert W.stepLines(L.spaceTrader(), "click the Warp button") == [] and W.stepLines(None, "click Save") == []
assert W.stepLines(L.spaceTrader(), "type my secret diary entry") == []
assert len(W.stepLines(L.spaceTrader(), "press New Game, then Load, then Save")) == W.STEP_LINES
print("OK")
