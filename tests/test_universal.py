# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Working a task out, the one general loop (claw/universal.py): look, one small step, check, look again. Plain
Python, on programs made up by the test that answer to presses and typing: an editor with menus and a Save As
dialog, a program whose own action does nothing, a window that ignores every press (as a game does), and a program
that asks a question of its own. Checked: how the loop adapts to the model, the user's own text, who is asked what
at each level of asking, that a thing the words name or that only opens is not asked about, that a thing that
changes something and that nobody named is, the other ways where a press brings up nothing and the way that
worked kept, a program's own question left to the user, and where nothing here leads there.

  python tests/test_universal.py
"""
import harness  # noqa: F401
from visionClaw.claw import guide, universal

U = universal
Thing = guide.Thing

# --- The model's profile: how much it is shown and trusted with ---

tiny = U.profile({"small": True, "suggest": False})
small = U.profile({"small": True})
plain = U.profile({"small": False})
large = U.profile({"small": False, "moe": True, "totalB": 56.4})
assert (tiny.offered, small.offered, plain.offered, large.offered) == (4, 6, 8, 10), (tiny, small, plain, large)
assert not tiny.chooses and not tiny.mayDecline and small.chooses and plain.mayDecline
assert tiny.rounds == U.MIN_ROUNDS and plain.rounds == U.ROUNDS
# A model that answers fast here may take more steps; a slow one fewer; a very small one never more.
assert U.profile({"small": False}, usual=2.0).rounds == U.MAX_ROUNDS
assert U.profile({"small": False}, usual=60.0).rounds < U.ROUNDS
assert U.profile({"small": True, "suggest": False}, usual=1.0).rounds == U.MIN_ROUNDS
# A model nothing is known of is an everyday one, and a dense model of many billions counts as large.
assert U.profile(None) == plain and U.profile({"totalB": 27}).offered == 10
assert U.level("nonsense") == U.ASK_TASK and U.level("step") == U.ASK_STEP

# --- The user's own text ---

for said, texts in {
		"save this as report.txt": ["report.txt"],
		"save it as \"My letter\"": ["My letter"],
		"make a new folder called Tax 2026 in Documents": ["Tax 2026"],
		"search for \"blue shoes\" here": ["blue shoes"],
		"save this as a pdf": [],
		"open example.com": [],
		"make the text bigger": [],
		"use version 3.5 of it": [],
		"name it \"a.b\" and save as notes.md": ["a.b", "notes.md"]}.items():
	assert U.ownText(said) == texts, (said, U.ownText(said))
assert U.isFileName("report.txt") and not U.isFileName("My letter")

# --- What a press does, and who named it ---

assert U.effect(Thing("File", "menu item")) == U.OPENS
assert U.effect(Thing("Save as...", "menu item")) == U.OPENS
assert U.effect(Thing("View", "tab")) == U.OPENS
assert U.effect(Thing("Word wrap", "menu item")) == U.CHANGES
assert U.effect(Thing("OK", "button")) == U.CHANGES
assert U.effect(Thing("Delete account", "button")) == U.FINAL
assert U.effect(Thing("Send", "button")) == U.FINAL
assert U.named("save this as report.txt", Thing("Save as", "menu item"))
assert U.named("turn on word wrap", Thing("Word wrap", "menu item"))
assert not U.named("save this as report.txt", Thing("File", "menu item"))
assert not U.named("save this as report.txt", Thing("Don't save", "button"))

# Asked or not, by level. A thing the words name, and one that only opens, are done and said; a thing nobody named
# that changes something is asked about, and says who chose it; what may not be taken back is always asked.
goal = "turn on word wrap"
opens = U.Move(U.PRESS, Thing("View", "menu item"), "", True)
namedOne = U.Move(U.PRESS, Thing("Word wrap", "menu item"), "", False)
chosen = U.Move(U.PRESS, Thing("Status bar", "menu item"), "", True)
byCode = U.Move(U.PRESS, Thing("Status bar", "menu item"), "", False)
final = U.Move(U.PRESS, Thing("Delete word wrap", "button"), "", False)
typing = U.Move(U.TYPE, Thing("File name", "edit field"), "report.txt", False)
for asking in (U.ASK_TASK, U.ASK_FINAL):
	assert U.question(asking, opens, goal, 1) is None
	assert U.question(asking, namedOne, goal, 2) is None
	assert U.question(asking, typing, goal, 2) is None
	asked = U.question(asking, chosen, goal, 2)
	assert asked is not None and "does not name Status bar menu item; the model chose it" in asked[0], asked
	assert "VisionClaw chose it" in U.question(asking, byCode, goal, 2)[0]
	assert "may not be possible to take back" in U.question(asking, final, goal, 2)[0]
for move in (opens, namedOne, chosen, final, typing):
	assert U.question(U.ASK_STEP, move, goal, 1) is not None, move
# No question holds a model's role, an example or anything only sight tells.
for text in (U.firstQuestion("save this", "notepad", "press File"), U.question(U.ASK_TASK, chosen, goal, 2)[0]):
	assert not any(word in text.lower() for word in ("vision model", "coder model", "for example", "click the", "look at")), text


# --- A program made up by the test ---

class Program:
	"""An editor: a menu bar, a File menu with Save and Save as, a View menu with Word wrap and Zoom, and a Save As
	dialog with a field for the name. It answers to presses and typing, and writes down what was done."""

	def __init__(self, name="notepad", deaf=(), needs=None, asksOnSave=False):
		self.name, self.title = name, "Untitled - Notepad"
		self.open, self.dialog, self.typed, self.saved, self.wrap, self.log = "", "", {}, "", False, []
		# deaf: names whose press does nothing whatever the way; needs: {name: the one way that works for it}.
		self.deaf, self.needs, self.asksOnSave = set(deaf), dict(needs or {}), asksOnSave
		self.asking = False

	def look(self):
		things = [Thing("File", "menu item"), Thing("Edit", "menu item"), Thing("View", "menu item")]
		title = self.title
		if self.asking:
			things, title = [Thing("Yes", "button"), Thing("No", "button"), Thing("Cancel", "button")], "Confirm Save As"
		elif self.dialog == "save":
			things = [Thing("File name", "edit field"), Thing("Save as type", "combo box"), Thing("Save", "button"), Thing("Cancel", "button")]
			title = "Save As"
		elif self.open == "File":
			things += [Thing("New", "menu item"), Thing("Open...", "menu item"), Thing("Save", "menu item"), Thing("Save as...", "menu item"),
				Thing("Print...", "menu item"), Thing("Exit", "menu item")]
		elif self.open == "View":
			things += [Thing("Zoom", "menu item"), Thing("Status bar", "menu item", checked=True),
				Thing("Word wrap", "menu item", checked=self.wrap)]
		return things, title, self.name

	def press(self, thing, way):
		self.log.append((thing.name, way))
		name = thing.name
		if name in self.deaf or (name in self.needs and self.needs[name] != way):
			return True
		if name in ("File", "View", "Edit"):
			self.open = name
		elif name == "Save as...":
			self.open, self.dialog = "", "save"
		elif name == "Save" and self.dialog == "save":
			if self.asksOnSave:
				self.asking = True
			else:
				self.dialog, self.saved = "", self.typed.get("File name", "")
		elif name == "Word wrap":
			self.wrap, self.open = not self.wrap, ""
		elif name == "Cancel":
			self.dialog, self.asking = "", False
		return True

	def type(self, thing, text):
		self.typed[thing.name] = text
		return True, ""


def run(program, goal, prof=plain, asking=U.ASK_TASK, answers=None, choice=None, **more):
	"""Work a goal out on a program. answers: what the user says to each question, in order (0 is yes); choice:
	what the model chooses, a function of the things. Returns (outcome, the questions asked, what was said)."""
	asked, saidNow, answers = [], [], list(answers or [])

	def ask(question, choices):
		asked.append(question)
		return answers.pop(0) if answers else 0

	def choose(goal, things, question):
		assert "The user wants to" in question and "Things in the window" in question
		return choice(things) if choice else None

	out = U.work(goal, program.look, program.press, program.type, choose, ask, saidNow.append, prof, asking, **more)
	return out, asked, saidNow


def pick(name):
	"""A model that chooses the thing with this name, or none."""
	return lambda things: next((index for index, thing in enumerate(things) if thing.name == name), None)


# "Save this as report.txt": File is the only way on that plain code finds (it opens more), Save as is named by
# the words, the name is the user's own text, Save is named too. One yes for the whole task, no other question.
editor = Program()
out, asked, saidNow = run(editor, "save this as report.txt", choice=pick("File"))
assert out.reached is True and editor.saved == "report.txt", (out.text, editor.log, editor.typed)
assert [name for name, _way in editor.log] == ["File", "Save as...", "Save"], editor.log
assert len(asked) == 1 and "works it out in notepad" in asked[0] and "The first step: press File" in asked[0], asked
assert len(saidNow) == 4 and saidNow[2] == "Step 3: type what you said into File name edit field.", saidNow
assert out.text.endswith("That did it, as far as the window shows."), out.text
# What worked is one line for the program's scratchpad; the text that was typed is never in it.
assert out.route == "To save this as report.txt: press File, then press Save as..., then type the text into File name, then press Save.", out.route
assert "report.txt" not in out.route.split(":", 1)[1]
assert [step["did"] for step in out.steps] == [U.PRESS, U.PRESS, U.TYPE, U.PRESS]

# The user says no to the task: nothing is pressed.
editor = Program()
out, asked, _said = run(editor, "save this as report.txt", answers=[2], choice=pick("File"))
assert out.declined and out.text == U.SAID_NO and not editor.log and out.reached is None
# "Not that way; plan it instead": nothing is pressed, and the outcome says that nothing was done here, so that the
# task is planned ahead as it was before there was a loop. A wrong first step never ends the request.
editor = Program()
out, asked, _said = run(editor, "save this as report.txt", answers=[1], choice=pick("File"))
assert out.nothing and not out.declined and out.text == U.NOT_THAT_WAY and not editor.log, out.text
assert U.YES_GO[1].startswith("No, not that way")
# The task stops right after a step that opened a menu: that the menu is still open, and that Escape closes it, is
# said. Here the model chooses View and then finds nothing in it for the task.
editor = Program()
picks = [pick("View"), lambda things: None]
out, asked, _said = run(editor, "make the lines fold", choice=lambda things: picks.pop(0)(things) if picks else None)
assert [name for name, _way in editor.log] == ["View"] and out.text.endswith(U.STILL_OPEN), (editor.log, out.text)

# Asked only before what cannot be taken back: no question at all for this task.
editor = Program()
out, asked, _said = run(editor, "save this as report.txt", asking=U.ASK_FINAL, choice=pick("File"))
assert out.reached and not asked and editor.saved == "report.txt"

# Asked before every step: four questions, and a no at the third stops there with nothing typed.
editor = Program()
out, asked, _said = run(editor, "save this as report.txt", asking=U.ASK_STEP, answers=[0, 0, 1], choice=pick("File"))
assert len(asked) == 3 and not editor.typed and out.reached is False, (asked, out.text)
assert "Stopped before step 3" in out.text

# "Turn on word wrap": the model chooses View, which only opens; Word wrap is named by the words and its state
# changed, so it is done without a question beyond the one yes.
editor = Program()
out, asked, _said = run(editor, "turn on word wrap", choice=pick("View"))
assert out.reached and editor.wrap and len(asked) == 1, (out.text, asked)

# A thing nobody named that changes something is asked about, and says that the model chose it.
editor = Program()
out, asked, _said = run(editor, "make long lines fold", choice=lambda things: pick("View")(things) if pick("View")(things) is not None else pick("Word wrap")(things))
assert len(asked) == 2 and "does not name Word wrap menu item; the model chose it" in asked[1], asked
assert out.reached and editor.wrap
# ... and a no leaves it as it was. The question has three answers: the last one stops there.
assert U.NOT_THAT == ("Yes, press it", "No, not that one; look further", "No, stop here")
editor = Program()
out, asked, _said = run(editor, "make long lines fold", answers=[0, 2],
	choice=lambda things: pick("View")(things) if pick("View")(things) is not None else pick("Word wrap")(things))
assert not editor.wrap and out.reached is False and out.declined and "Stopped before step 2" in out.text
# "Not that one": the thing is set aside, takes no step, and is never offered again; the model chooses among what is
# left. Here it first chooses Zoom, which the user says is not the one, then Word wrap.
editor = Program()
shown = []


def zoomFirst(things):
	shown.append([thing.name for thing in things])
	for name in ("View", "Zoom", "Word wrap"):
		if pick(name)(things) is not None:
			return pick(name)(things)
	return None


out, asked, said = run(editor, "make long lines fold", answers=[0, 1, 0], choice=zoomFirst)
assert out.reached is True and editor.wrap and [name for name, _way in editor.log] == ["View", "Word wrap"], (editor.log, out.text)
assert "does not name Zoom menu item" in asked[1] and "does not name Word wrap menu item" in asked[2], asked
assert "Zoom" in shown[1] and "Zoom" not in shown[2] and any("Not Zoom menu item. Looking further." in line for line in said), (shown, said)
# After "not that one" the model is first shown the things that were there before View was opened; it says that none
# of them leads there, and is then shown what is left of the menu.
assert shown[2] == ["File", "Edit"] and shown[3] == ["Status bar", "Word wrap"], shown
assert "Step 2: pressed Word wrap menu item" in out.text, out.text
# At most twice in a task: the third such question has only yes and stop.
editor = Program()
def leafFirst(things):
	"""A scripted model that takes the first thing that is no menu of the menu bar, else View, else none."""
	for index, thing in enumerate(things):
		if thing.name not in ("File", "Edit", "View"):
			return index
	return pick("View")(things)


out, asked, said = run(editor, "make long lines fold", answers=[0, 1, 1, 1], choice=leafFirst)
assert len(asked) == 4 and out.declined and not editor.wrap, (asked, out.text)
assert "Zoom" in asked[1] and "Status bar" in asked[2] and "Word wrap" in asked[3], asked

# A very small model is not asked to choose: where plain code's best shares too little with what is wanted,
# nothing is done and nothing is asked, so that the caller can plan another way.
editor = Program()
out, asked, _said = run(editor, "make long lines fold", prof=tiny, choice=pick("View"))
assert out.nothing and not asked and not editor.log
# Where the model says that none leads there at the first look, likewise.
editor = Program()
out, asked, _said = run(editor, "order a pizza", choice=lambda things: None)
assert out.nothing and not asked and not editor.log and out.text == U.NOTHING_HERE
# A window with nothing in it.
out = U.work("do it", lambda: ([], "", "game"), None, None, None, None, None, plain)
assert out.nothing

# --- Where the general way breaks ---

# The menu's own action does nothing here; the keyboard opens it. That is found by trying, said, and kept for the
# program and the kind of thing, so that it comes first the next time.
kept = {}
editor = Program(needs={"View": U.KEYS})
out, asked, saidNow = run(editor, "turn on word wrap", choice=pick("View"),
	learnWay=lambda program, kind, way: kept.__setitem__((program, kind), way))
assert out.reached and editor.wrap, out.text
assert editor.log[:2] == [("View", U.OWN), ("View", U.KEYS)], editor.log
assert kept == {("notepad", "menu item"): U.KEYS}, kept
assert "Pressing it by its own action brought up nothing." in saidNow and "by the keyboard" in out.text
# The next time the kept way is tried first, and nothing breaks.
editor = Program(needs={"View": U.KEYS, "Word wrap": U.KEYS})
out, _asked, _said = run(editor, "turn on word wrap", choice=pick("View"), knownWay=lambda program, kind: kept.get((program, kind)))
assert editor.log == [("View", U.KEYS), ("Word wrap", U.KEYS)] and out.reached, editor.log

# A window that ignores every press, as a game does: every way is tried for a thing that opens, then the walk
# stops, says so, and says what can be tried instead by where the user is.
game = Program(name="game", deaf=("File", "Edit", "View"))
out, asked, _said = run(game, "turn on word wrap", choice=pick("View"))
assert [way for _name, way in game.log] == list(U.WAYS) and out.broke["ways"] == list(U.WAYS), (game.log, out.broke)
assert out.reached is False and "brought up nothing" in out.text and "inspect this window" in out.text, out.text
# A dead end does not end the task: the thing is set aside and another is chosen from the same look. Here the model
# first chooses Edit, which is deaf, then View, which leads there. The model is told what brought up nothing.
editor = Program(deaf=("Edit",))
order = ["Edit", "View"]
told = []


def chooseAndNote(things):
	return pick(order.pop(0))(things) if order else None


out, asked, _said = run(editor, "turn on word wrap", choice=chooseAndNote)
assert out.reached is True and editor.wrap, (out.text, editor.log)
assert [name for name, _way in editor.log] == ["Edit", "Edit", "Edit", "View", "Word wrap"], editor.log
assert "pressing Edit menu item brought up nothing" in out.text and "inspect this window" not in out.text, out.text
# Two dead ends in a row end it, with what can be tried instead said once.
game = Program(name="game", deaf=("File", "Edit", "View"))
order = ["Edit", "View"]
out, asked, _said = run(game, "turn on word wrap", choice=chooseAndNote)
assert len(game.log) == 6 and out.text.count("inspect this window") == 1 and out.reached is False, (game.log, out.text)
# Where NVDA knows next to nothing of the window, the overlay is named; on a web page, the page's inspection.
assert "NVDA+Alt+O" in U.wayOut(U.Seen([], "", "game", True, False), Thing("Play", "button"))
assert "check this page" in U.wayOut(U.Seen([], "", "chrome", False, True), Thing("Play", "button"))

# A thing that changes something and brought up nothing is never pressed a second way by itself: it may then be
# done twice. The user is asked, and a no stops there.
editor = Program(deaf=("Word wrap",))
out, asked, _said = run(editor, "turn on word wrap", choice=pick("View"))
assert [entry for entry in editor.log if entry[0] == "Word wrap"] == [("Word wrap", U.OWN)], editor.log
# It is not asked about either: the answer says that VisionClaw cannot tell, and the words that press it the other way.
assert len(asked) == 1 and "cannot tell whether that did it. If it did nothing, say: click Word wrap with the mouse." in out.text, (asked, out.text)

# --- A question of the program's own is the user's to answer ---

editor = Program(asksOnSave=True)
out, asked, _said = run(editor, "save this as report.txt", choice=pick("File"))
assert out.handed and "yours to answer" in out.text and "Yes button, No button, Cancel button" in out.text, out.text
assert ("Yes", U.OWN) not in editor.log and len(asked) == 1

# --- Another program comes to the front: the yes was for the first one ---

class Launcher(Program):
	def press(self, thing, way):
		super().press(thing, way)
		if thing.name == "Print...":
			self.name, self.title, self.open = "printui", "Print", ""
		return True

	def look(self):
		if self.name == "printui":
			return [Thing("Printer", "combo box"), Thing("Print", "button")], self.title, self.name
		return super().look()


launcher = Launcher()
out, asked, _said = run(launcher, "print this", answers=[0, 1], choice=pick("File"))
assert len(asked) == 2 and "Another program is in front now, printui" in asked[1] and "Stopped there" in out.text, (asked, out.text)
# VisionClaw's own windows, and NVDA's, are never worked.
launcher = Launcher()
out, asked, _said = run(launcher, "print this", choice=pick("File"), own=("printui",))
assert "does not work those" in out.text and len(asked) == 1

# --- The limit of steps follows the model, and is said ---

class Endless(Program):
	def look(self):
		count = len(self.log)
		return [Thing(f"Hidden {count}", "menu item")], self.title, self.name


endless = Endless()
out, _asked, _said = run(endless, "find the hidden thing", prof=tiny)
assert len(endless.log) == tiny.rounds and f"That was {tiny.rounds} steps" in out.text, (len(endless.log), out.text)

# The candidates: where nothing is about what is wanted, what the last step brought up comes first.
things = [Thing("File", "menu item"), Thing("Zoom", "menu item"), Thing("Status bar", "menu item")]
ranked, sure = U.candidates("make the text bigger", things, [], {"zoom", "status bar"}, (), 8)
assert [thing.name for _points, thing in ranked][:2] == ["Zoom", "Status bar"] and sure is None, ranked
# The model is shown the window's other things too, those that open something first: it can tell by its meaning what
# plain words do not. A field to type in is never among the things to press.
buttons = [Thing("Previous", "button"), Thing("Play", "button"), Thing("Shuffle", "toggle button"), Thing("Playback", "menu button"),
	Thing("Search", "edit field")]
ranked, sure = U.candidates("play the songs in random order", buttons, [], set(), ())
names = [thing.name for _points, thing in ranked]
assert names[0] == "Play" and set(names) == {"Play", "Playback", "Previous", "Shuffle"} and names.index("Playback") < names.index("Shuffle"), names
# What the words mean, not what they merely hold: Play is one word of four, so plain code is not sure of it, and a
# press of it is asked about; Word wrap is all of "turn on word wrap".
assert sure is None
assert not U.meant("play the songs in random order", Thing("Play", "button")) and U.named("play the songs in random order", Thing("Play", "button"))
assert U.meant("turn on word wrap", Thing("Word wrap", "menu item")) and U.meant("show the status bar", Thing("Status bar", "menu item"))
assert U.meant("save this as report.txt", Thing("Save as...", "menu item"), ["report.txt"])
assert not U.meant("ask for a read receipt for this message", Thing("Message", "tab"))
assert U.question(U.ASK_TASK, U.Move(U.PRESS, Thing("Play", "button"), "", False), "play the songs in random order", 2) is not None
# A kind that only opens is never said to be final, whatever its name says; a button of that name is.
assert U.effect(Thing("Format Text", "tab")) == U.OPENS and U.effect(Thing("Format", "button")) == U.FINAL
assert U.effect(Thing("Delete", "menu item")) == U.FINAL

# --- The model is offered a handful at a time; where it says none leads there, the next handful ---

class Ribbon(Program):
	"""A window with eleven tabs, more than one handful, where the tenth leads there."""

	def look(self):
		tabs = [Thing(f"Tab {number}", "tab") for number in range(1, 12)]
		if self.open:
			tabs.append(Thing("Sideways", "button", checked=self.wrap))
		return tabs, self.title, self.name

	def press(self, thing, way):
		self.log.append((thing.name, way))
		if thing.name == "Tab 10":
			self.open = "Tab 10"
		elif thing.name == "Sideways":
			self.wrap = True
		return True


ribbon = Ribbon()
batches = []


def tenth(things):
	batches.append([thing.name for thing in things])
	return pick("Tab 10")(things) if any(thing.name == "Tab 10" for thing in things) else pick("Sideways")(things)


out, asked, _said = run(ribbon, "turn the page sideways", choice=tenth, answers=[0, 0])
assert batches[0] == [f"Tab {number}" for number in range(1, 9)] and batches[1][:2] == ["Tab 9", "Tab 10"], batches
assert [name for name, _way in ribbon.log] == ["Tab 10", "Sideways"] and out.reached is True, (ribbon.log, out.text)

# --- A request that has nothing to do with the window ---

# The model says at the first look that none of the window's things leads there: nothing is pressed or asked, and the
# outcome says nothing was done here, so that it is planned ahead as it always was.
editor = Program()
out, asked, _said = run(editor, "remind me to call the dentist", choice=lambda things: None)
assert out.nothing and out.text == U.NOTHING_HERE and not editor.log and not asked, (out.text, editor.log)
# The model chooses a thing all the same: the one question names that step, and "not that way" has the same end.
editor = Program()
out, asked, _said = run(editor, "remind me to call the dentist", choice=pick("File"), answers=[1])
assert out.nothing and out.text == U.NOT_THAT_WAY and not editor.log and len(asked) == 1, (out.text, asked)
assert "The first step: press File menu item." in asked[0], asked
# A very small model is not asked to choose: without a word in common, nothing is done here.
editor = Program()
out, asked, _said = run(editor, "remind me to call the dentist", prof=tiny, choice=pick("File"))
assert out.nothing and not asked and not editor.log
# No model is asked a yes or no about the request before that: work takes no such callable.
import inspect
assert "about" not in inspect.signature(U.work).parameters and not hasattr(U, "ABOUT_SYSTEM")

# --- A window that wants text the request does not give is the user's ---

class Mail(Program):
	def look(self):
		if self.dialog == "attach":
			return [Thing("File name", "edit field"), Thing("Insert", "button"), Thing("Cancel", "button")], "Insert File", self.name
		return [Thing("Attach File", "button"), Thing("Send", "button")], "Hello - Message", self.name

	def press(self, thing, way):
		self.log.append((thing.name, way))
		if thing.name == "Attach File":
			self.dialog = "attach"
		return True


mail = Mail(name="mail")
out, asked, _said = run(mail, "attach a file to this email", choice=pick("Insert"))
assert [name for name, _way in mail.log] == ["Attach File"] and out.handed, (mail.log, out.text)
assert "wants something typed, into File name edit field" in out.text and "yours to type" in out.text, out.text

# What a step brought up is offered on its own first; the things that were there before only after the model said
# that none of these leads there.
def names(groups):
	return [[thing.name for thing in group] for group in groups]


a, b, c, d, e = (Thing(name, "button") for name in "abcde")
# b and c are what the last step brought up; a is about the request by its words; d and e were there before. A thing
# the step brought up is in the first handful whatever its points (the walk's own ranking gives an opener fewer).
assert names(U.handfuls([(0.4, a), (0.06, b), (0.05, c), (0.03, d), (0.0, e)], 8, {"b", "c"})) == [["a", "b", "c"], ["d", "e"]]
# The user said of one of them that it is not the one: the things that were there before come first.
assert names(U.handfuls([(0.06, b), (0.05, c), (0.03, d), (0.0, e)], 8, {"b", "c"}, True)) == [["d", "e"], ["b", "c"]]
# At the first look nothing was brought up: all of them in their order, a handful at a time.
assert names(U.handfuls([(0.4, a), (0.03, d), (0.0, e)], 2)) == [["a", "d"], ["e"]]
assert len(U.handfuls([(0.0, Thing(str(n), "button")) for n in range(40)], 4)) == U.BATCHES
# A thing the program itself says opens something is known to open, whatever its name; a split button is not.
assert U.effect(Thing("Effects", "menu item")) == U.CHANGES and U.effect(Thing("Effects", "menu item", opens=True)) == U.OPENS
assert U.effect(Thing("Sort by", "menu item", opens=True)) == U.OPENS
# More than half of the telling words: one of two is not enough.
assert not U.meant("play it backwards", Thing("Play", "button")) and U.meant("turn on the filter", Thing("Filter", "toggle button"))
# The thing that is all of what the words ask for ends the task once something came of it; a thing they only mean in
# part does not.
assert U.whole("open the equalizer", Thing("Equalizer", "menu item")) and not U.whole("go to the controller settings", Thing("Controller", "list item"))
# Only where the words ask for the thing to be brought up: "print this" is not done once Print... opened its dialog.
assert not U.whole("print this", Thing("Print...", "menu item")) and U.whole("show the status bar", Thing("Status bar", "menu item"))
editor = Program()
out, asked, _said = run(editor, "open the view menu", choice=pick("File"))
assert [name for name, _way in editor.log] == ["View"] and out.reached is True, (editor.log, out.text)
# The very thing the words name brought up nothing: nothing else is tried in its place.
dead = Program(deaf=("View",))
out, asked, _said = run(dead, "open the view menu", choice=pick("File"))
assert {name for name, _way in dead.log} == {"View"} and out.reached is False and "inspect this window" in out.text, (dead.log, out.text)

# A press that changed nothing VisionClaw can find is never called done.
quiet = Program(deaf=("Word wrap",))
out, asked, _said = run(quiet, "turn on word wrap", choice=pick("View"))
assert out.reached is False and "That did it" not in out.text and "cannot tell whether that did it" in out.text, out.text
# The field for the user's text: a field for a name gets a file's name; with no field, none.
dialog = [Thing("File name", "edit field"), Thing("Save as type", "combo box"), Thing("Save", "button")]
assert U.fieldFor("save this as report.txt", "report.txt", dialog, {"file name", "save as type", "save"}, set()).name == "File name"
assert U.fieldFor("save this as report.txt", "report.txt", things, set(), set()) is None
assert U.fieldFor("search for \"cats\"", "cats", [Thing("Search", "edit field"), Thing("Address", "edit field")], set(), set()).name == "Search"

# A list item only selects or opens (a page of a settings program): chosen by a model, it is done and said, not asked
# about, as a tab or a menu is.
assert U.effect(Thing("Personalization", "list item")) == U.OPENS and U.effect(Thing("Colors", "tree item")) == U.OPENS
assert U.question(U.ASK_TASK, U.Move(U.PRESS, Thing("Personalization", "list item"), "", True), "turn off transparency", 2) is None

# A question in between is a gap (claw/verify.py; the owner, 2026-11-24): where another window is in front after the
# user answered, nothing more is done, and what was done so far is still said. Here every step is asked about; after
# the second question another window is in front.
editor = Program()
questions = []


def askThenAway(question, choices):
	questions.append(question)
	if len(questions) == 2:
		raise U.Away("The window in front is now Calculator, not Untitled - Notepad, which was in front when you were asked.")
	return 0


out = U.work("save this as report.txt", editor.look, editor.press, editor.type,
	lambda goal, things, question: pick("File")(things), askThenAway, lambda sentence: None, plain, U.ASK_STEP)
assert [name for name, _way in editor.log] == ["File"] and not editor.saved, editor.log
# The File menu that step 1 opened is still open in the window that was left: that is said too.
assert out.text.startswith("Step 1: pressed File menu item.") and out.text.endswith(
	"which was in front when you were asked. VisionClaw stopped here. " + U.STILL_OPEN), out.text
assert out.reached is False and len(out.steps) == 1
# Before the first step: nothing was pressed at all.
editor = Program()
del questions[:]
questions.append("one before")
out = U.work("save this as report.txt", editor.look, editor.press, editor.type,
	lambda goal, things, question: pick("File")(things), askThenAway, lambda sentence: None, plain)
assert editor.log == [] and out.steps == [] and "VisionClaw stopped here." in out.text, (editor.log, out.text)

print("test_universal: OK")
