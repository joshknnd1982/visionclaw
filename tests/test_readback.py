# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Every tool that changes something looks again afterwards (CLAUDE.md, the rule "One small thing, then check it,
then the next; and VisionClaw cleans up after itself"). The owner said on 2026-11-23: "visionclaw must use a tool,
verify, use another tool, verify, do one small thing, verify, another, verify".

What is checked, with plain Python; nothing of the real computer is touched:

  1. claw/tools.py: a tool declares how it looks again (readback=): a named kind its own code does (the state read
     again, the picture compared, the file read again), a function that Registry.call runs right after the tool, or
     "not possible, because ..." with the reason. A function's look is part of the step: the step is not done until it
     looked. What it found is added to the result; where it finds that the change is not there, the step fails with
     its sentence; where it cannot look, the sentence says that nothing was confirmed.
  2. Every tool of the add-on registered with changes=True declares one (read from the source with Python's own
     parser), and so do the tools that write without being registered so. The few that do not yet are listed in
     PENDING, each with its reason; a tool on that list that declares one fails the test, so that the list only
     shrinks.

Not covered, and said so: whether a declared look is right for every branch of its tool (that is the tool's own test,
mostly in tests/test_nvda_stub.py), and anything inside NVDA.

  python tests/test_readback.py
"""
import ast
import os

import harness
from visionClaw.claw import tools
from visionClaw.claw.tools import Registry, Result, Tool, ToolError

PLUGIN = harness.PLUGIN_DIR
done = [0]


def check(holds, what):
	assert holds, what
	done[0] += 1


# Tools that write although they are not registered with changes=True. They must declare a read-back too.
WRITES_TOO = {
	"remember": "keeps a memory as a file in the data folder",
	"get_voice": "downloads the speech model into the data folder",
	"classic_speech": "changes the add-on ClassicSpeech's level and schemes, after a question",
}

# The tools that do not declare a read-back yet, each with its reason. Keep it short; a tool that gets one comes off.
_PART = "some of what it changes is read back, not all of it or not in every branch"
PENDING = {}


class _Task:
	pass


def _registry(fn, readback, changes=True):
	registry = Registry()
	registry.add(Tool("change_it", "change it", fn, {"what": {"type": "string", "description": "what"}},
		changes=changes, readback=readback))
	return registry


def testDeclarations():
	# The named kinds of a tool whose own code looks again, and the reason where nothing can be looked at.
	for kind in (tools.STATE, tools.PICTURE, tools.FILE):
		tool = Tool("t", "t", lambda task, **form: "x", changes=True, readback=kind)
		check(tools.readbackOf(tool) == ("own", kind), f"the kind {kind} is kept")
	tool = Tool("t", "t", lambda task, **form: "x", changes=True, readback=tools.notPossible("Windows reports nothing"))
	check(tools.readbackOf(tool) == ("not possible", "Windows reports nothing"), "the reason is kept")
	look = lambda task, form, text: None
	tool = Tool("t", "t", lambda task, **form: "x", changes=True, readback=look)
	check(tools.readbackOf(tool) == ("check", look), "a function is kept")
	check(tools.readbackOf(Tool("t", "t", lambda task, **form: "x", changes=True)) is None, "nothing declared is None")
	for wrong in ("looked", "", 3):
		try:
			Tool("t", "t", lambda task, **form: "x", changes=True, readback=wrong)
		except ValueError:
			check(True, "an unknown kind is refused")
		else:
			raise AssertionError(f"{wrong!r} was taken for a read-back")
	try:
		tools.notPossible("  ")
	except ValueError:
		check(True, "not possible needs its reason")
	else:
		raise AssertionError("a read-back that is not possible was declared without a reason")
	registry = Registry()
	registry.add(Tool("a", "a", lambda task: "x", changes=True, readback=tools.STATE))
	registry.add(Tool("b", "b", lambda task: "x", changes=True))
	registry.add(Tool("c", "c", lambda task: "x", looks=True))
	check(registry.undeclared() == ["b"], "the registry names the tools that change something and declare nothing")


def testCalls():
	seen = []

	def agrees(task, form, text):
		seen.append((form, text))
		return None
	worked, result = _registry(lambda task, what: f"Set {what}.", agrees).call(_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set x." and seen == [({"what": "x"}, "Set x.")],
		"a look that agrees adds nothing, and it is given the form and the sentence")

	def found(task, form, text):
		return "Read again: it is x now."
	worked, result = _registry(lambda task, what: f"Set {what}.", found).call(_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set x. Read again: it is x now.", "what a look found is added to the sentence")

	def differs(task, form, text):
		raise ToolError("Looked again: it is still y, so x was not set.")
	worked, result = _registry(lambda task, what: f"Set {what}.", differs).call(_Task(), "change_it", {"what": "x"})
	check(not worked and result == "Looked again: it is still y, so x was not set.",
		"a look that finds the change is not there fails the step with its own sentence")

	def broken(task, form, text):
		raise RuntimeError("no window")
	worked, result = _registry(lambda task, what: f"Set {what}.", broken).call(_Task(), "change_it", {"what": "x"})
	check(worked and result.startswith("Set x. ") and "could not look again" in result and "not confirmed" in result,
		"a look that cannot look says that nothing was confirmed")

	class Cancelled(Exception):
		pass

	def stopped(task, form, text):
		raise Cancelled()
	try:
		_registry(lambda task, what: "Set.", stopped).call(_Task(), "change_it", {"what": "x"})
	except Cancelled:
		check(True, "a stop during the look is passed on")
	else:
		raise AssertionError("a stop during the look was swallowed")

	ran = []

	def never(task, form, text):
		ran.append(1)

	def fails(task, what):
		raise ToolError("Could not set it.")
	worked, result = _registry(fails, never).call(_Task(), "change_it", {"what": "x"})
	check(not worked and result == "Could not set it." and not ran, "a tool that failed is not looked at again")

	task = _Task()
	worked, result = _registry(lambda task, what: Result("Set x.", {"value": 1}), found).call(task, "change_it", {"what": "x"})
	kept = tools.lastResult(task)
	check(worked and result == "Set x. Read again: it is x now." and kept.data.get("readback") == "Read again: it is x now."
		and kept.data.get("value") == 1, "a Result keeps its facts and what the look found beside them")

	worked, result = _registry(lambda task, what: "Set.", tools.STATE).call(_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set.", "a tool whose own code looks again is left as it is")
	worked, result = _registry(lambda task, what: "Set.", tools.notPossible("nothing reports it")).call(
		_Task(), "change_it", {"what": "x"})
	check(worked and result == "Set.", "a declared reason changes nothing the user hears")


def _place(**facts):
	base = {"app": "notepad", "title": "Untitled - Notepad", "windowRole": "FRAME", "focusRole": "EDITABLETEXT",
		"focusRoleText": "edit", "focusName": "Text editor", "focusStates": ["FOCUSED"], "focusValue": "", "browse": None}
	base.update(facts)
	return base


def testKeysAndTyping():
	from visionClaw.claw import readback
	before = _place()
	said = readback.keysText(before, _place(app="notepad", title="Save as", windowRole="DIALOG", focusRole="EDITABLETEXT",
		focusRoleText="edit", focusName="File name:", message="Save the file", defaultButton="Save"))
	check(said.startswith("Afterwards, you are on the edit \"File name:\" in the window \"Save as\"") and "Enter presses, is Save"
		in said, f"keys that moved the focus say where it is now: {said}")
	said = readback.keysText(before, _place(focusValue="hello"))
	check(said.startswith("Afterwards, you are on") and "it shows hello" in said, f"keys that changed the value say so: {said}")
	said = readback.keysText(before, _place())
	check("same" in said and "nothing NVDA can see changed" in said, f"keys that changed nothing NVDA can see say so: {said}")
	said = readback.keysText(before, {})
	check("could not read" in said and "not confirmed" in said, f"a place that cannot be read says so: {said}")
	said = readback.keysText({}, _place())
	check(said.startswith("Afterwards, you are on"), f"where nothing was read before, where the user is now is said: {said}")

	empty = {"value": "", "line": "", "protected": False}
	said = readback.typedText("garden  gloves", empty, {"value": "x garden gloves", "line": "", "protected": False})
	check("holds the typed text" in said, f"typed text that is there is said to be there: {said}")
	said = readback.typedText("garden gloves", empty, {"value": "", "line": "Garden gloves|", "protected": False})
	check("holds the typed text" in said, f"the line at the caret counts, in any case: {said}")
	said = readback.typedText("garden gloves", empty, {"value": "gardn", "line": "", "protected": False})
	check("changed" in said and "not in what NVDA reads" in said, f"a change without the text says so: {said}")
	said = readback.typedText("garden gloves", empty, dict(empty))
	check("no change" in said and "somewhere else" in said, f"no change at all says so: {said}")
	said = readback.typedText("secret", empty, {"value": "******", "line": "", "protected": True})
	check("password" in said and "secret" not in said, f"a password field is never read back: {said}")
	said = readback.typedText("x", empty, None)
	check("could not read" in said and "not confirmed" in said, f"a control that cannot be read says so: {said}")

	# A field's read-back is exact. Found inside NVDA on 2026-12-05: hello was still in wikipedia.org's search box, cats was
	# typed after it, "cats" inside "hellocats" counted as found, Enter was pressed and Wikipedia searched for hellocats.
	def field(value="", **more):
		return dict({"value": value, "line": "", "protected": False}, **more)

	check(readback.fieldText(field("hello")) == "hello" and readback.fieldText(field()) == "", "a field's value is what it holds")
	check(readback.fieldText(field("x", text="hello there\n")) == "hello there",
		"the field's own text, where NVDA read it, comes before its value, without the line end NVDA adds")
	check(readback.fieldText(field("hello", line="Search Wikipedia hello")) == "hello",
		"the line NVDA's stand-in text gives, the name and the value, is never what the field holds")
	check(readback.fieldText(None) is None and readback.fieldText(field("x", protected=True)) is None,
		"a password field, and a field that was not read, hold nothing that is known")
	check(not readback.fieldHolds("cats", field("hello"), field("hellocats"), readback.EMPTY)
		and not readback.fieldHolds("cats", field("hello"), field("hellocats"), readback.REPLACE),
		"cats typed after hello: the field does not hold the typed text and nothing else")
	check(readback.fieldHolds("cats", field("hello"), field("cats"), readback.REPLACE)
		and readback.fieldHolds("Cats ", field(), field("x", text="cats\n"), readback.EMPTY),
		"replaced, or empty before: it holds the typed text and nothing else, spaces and case aside")
	check(readback.fieldHolds("cats", field("hello"), field("hellocats"), readback.ADD)
		and readback.fieldHolds("cats", field("hello ", text="hello \n"), field("x", text="hello cats"), readback.ADD)
		and not readback.fieldHolds("cats", field("hello"), field("catshello"), readback.ADD)
		and not readback.fieldHolds("cats", field("hello"), field("cats"), readback.ADD),
		"added to: what it held before, followed by the typed text")
	check(not readback.fieldHolds("cats", field(), None, readback.EMPTY)
		and not readback.fieldHolds("cats", field(), field("cats", protected=True), readback.EMPTY)
		and not readback.fieldHolds("", field(), field(), readback.EMPTY), "what was not read holds nothing for certain")
	said = readback.filledText("cats", field(), field("cats"), readback.EMPTY)
	check(said == "Read back: the control in focus now holds the typed text.", f"an empty field that took the text: {said}")
	said = readback.filledText("cats", field("hello"), field("cats"), readback.REPLACE)
	check("holds the typed text and nothing else" in said, f"a replaced field says so: {said}")
	said = readback.filledText("cats", field("hello"), field("hellocats"), readback.ADD)
	check("what it held before, followed by the typed text" in said, f"a field added to says so: {said}")
	for way in (readback.EMPTY, readback.REPLACE):
		said = readback.filledText("cats", field("hello"), field("hellocats"), way)
		check("does not hold exactly what it should" in said and "hello" not in said,
			f"the typed text among more is said, never what else the field holds: {said}")
		check(readback.notSeen(said), "a field that holds more than was typed did not go well, so nothing is learned from it")
	said = readback.filledText("cats", field("hello"), field("hello"), readback.REPLACE)
	check("no change" in said and readback.notSeen(said), f"a field that did not change says so: {said}")
	said = readback.filledText("cats", field(), field("dogs"), readback.EMPTY)
	check("not in what NVDA reads" in said, f"a field that changed without the text says so: {said}")
	check("password" in readback.filledText("x", field(), field("x", protected=True), readback.EMPTY)
		and "could not read" in readback.filledText("x", field(), None, readback.EMPTY), "a password field and no reading, as before")
	# After Enter in a field of a web page, the page is looked at again: (address, title) before and after. Found inside
	# NVDA on 2026-12-05: "Then pressed Enter." was all the answer said, and the user had to find out which page came up.
	home, results = ("https://www.wikipedia.org/", "Wikipedia"), ("https://en.wikipedia.org/wiki/Cat", "Cat - Wikipedia")
	check(readback.enterText(home, results) == "The page is now: Cat - Wikipedia." and readback.pageChanged(home, results),
		"a page that changed after Enter is named")
	said = readback.enterText(home, home)
	check(said.startswith("Afterwards the page is still Wikipedia") and "still be loading" in said
		and not readback.pageChanged(home, home) and not readback.notSeen(said), f"a page that did not change says so: {said}")
	check(readback.pageChanged(home, (home[0], "cats - Search")) and readback.pageChanged(None, results),
		"a new title alone is a change; where nothing was read before, what is there now is said")
	said = readback.enterText(home, None)
	check("could not read" in said and "not confirmed" in said and not readback.pageChanged(home, None),
		f"a page that cannot be read afterwards says so: {said}")
	check(readback.enterText(home, ("https://x.example/", "")) == "The page changed.", "a page without a title is said to have changed")
	check("could not find the typed text" in readback.NO_ENTER and "does not hold exactly" in readback.NO_ENTER_MORE
		and "Enter was not pressed" in readback.NO_ENTER_MORE, "why Enter was not pressed is said for each case")

	from PIL import Image
	light, dark = Image.new("RGB", (60, 40), "white"), Image.new("RGB", (60, 40), "black")
	check(readback.pictureText(light, dark) == "The window's picture changed afterwards.", "a changed picture is said")
	said = readback.pictureText(light, light.copy())
	check("nothing in it had changed" in said and "may have done nothing" in said, f"an unchanged picture is said: {said}")
	for before, after in ((None, dark), (light, None), ("picture", "picture"), (light, Image.new("RGB", (10, 10)))):
		said = readback.pictureText(before, after)
		check("could not compare" in said and "not confirmed" in said, f"pictures that cannot be compared say so: {said}")


def testClicksAndOpening():
	from visionClaw.claw import readback
	from PIL import Image
	light, dark = Image.new("RGB", (60, 40), "white"), Image.new("RGB", (60, 40), "black")
	# A click whose window changed keeps its usual sentence: nothing is added.
	check(readback.clickText(light, dark) == "", "a click after which the picture changed adds nothing")
	said = readback.clickText(light, light.copy())
	check("nothing in it had changed" in said and "may have done nothing" in said, f"an unchanged picture is said: {said}")
	said = readback.clickText(None, dark)
	check("could not compare" in said and "not confirmed" in said, f"a click that could not be looked at says so: {said}")
	# A web page's item clicked one way, then the other after a yes (S5): the kept way first; what came of it.
	check(readback.webWays(None) == (readback.WEB_NVDA, readback.WEB_MOUSE) and readback.webWays(readback.WEB_MOUSE) == (
		readback.WEB_MOUSE, readback.WEB_NVDA), "the way kept for a site comes first")
	said = readback.otherClickText("Load more button", readback.WEB_MOUSE, True, "example.com", "kept")
	check(said.endswith("On example.com, VisionClaw clicks with the mouse first from now on.") and not readback.notSeen(said), said)
	said = readback.otherClickText("Load more button", readback.WEB_NVDA, True, "example.com", "kept")
	check(said.endswith("clicks the way NVDA does first again."), said)
	said = readback.otherClickText("Load more button", readback.WEB_MOUSE, False, "example.com")
	check("neither way may have done anything" in said and readback.notSeen(said), said)
	said = readback.otherClickText("Load more button", readback.WEB_MOUSE, None)
	check("not confirmed" in said and not readback.notSeen(said), said)
	check(not readback.notSeen(readback.firstClickText("Load more button", readback.WEB_NVDA)), "the first click, said after a second that worked")
	# Something opened: the window in front before and after, as (its handle, its name).
	changed, said = readback.openedText((5, "Desktop"), (9, "Recycle Bin"))
	check(changed is True and said == "The window in front is now: Recycle Bin.", f"a new window in front is said: {said}")
	changed, said = readback.openedText((5, "File Explorer"), (5, "Documents - File Explorer"))
	check(changed is True and said == "The window in front is now: Documents - File Explorer.",
		f"the same window that shows something else counts as changed: {said}")
	changed, said = readback.openedText((5, "Space Trader - Main Menu"), (5, "Space Trader - Main Menu"))
	check(changed is False and said == ("The window in front is still Space Trader - Main Menu, so it may still be "
		"starting, or it did not open."), f"the same window in front is said: {said}")
	changed, said = readback.openedText((5, "Desktop"), None)
	check(changed is None and "could not read the window in front" in said and "not confirmed" in said,
		f"a window in front that cannot be read says so: {said}")
	changed, said = readback.openedText(None, (9, ""))
	check(changed is True and said == "", f"a new window without a name adds nothing: {said}")


def _literal(node):
	return isinstance(node, ast.Constant)


def scan():
	"""Every tool the add-on registers, read from its source: {name: (file, line, changes, declared)}. A tool whose
	changes= is not written out as True or False is an error, because the test could not tell."""
	found, unclear = {}, []
	for folder, _dirs, files in os.walk(PLUGIN):
		for name in files:
			if not name.endswith(".py"):
				continue
			path = os.path.join(folder, name)
			with open(path, encoding="utf-8") as f:
				source = f.read()
			if "add(" not in source and "Tool(" not in source:
				continue
			for node in ast.walk(ast.parse(source)):
				if not isinstance(node, ast.Call) or not node.args or not _literal(node.args[0]):
					continue
				called = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
				if called not in ("add", "Tool") or not isinstance(node.args[0].value, str):
					continue
				keywords = {k.arg: k.value for k in node.keywords if k.arg}
				if "changes" in keywords and not _literal(keywords["changes"]):
					unclear.append(f"{os.path.relpath(path, PLUGIN)}:{node.lineno}")
					continue
				changes = "changes" in keywords and keywords["changes"].value is True
				if called == "add" and not (changes or "looks" in keywords or "tell" in keywords or len(node.args) >= 3):
					continue  # an add() that is no tool: a change recorded, a helper kept
				found[node.args[0].value] = (os.path.relpath(path, PLUGIN), node.lineno, changes, "readback" in keywords)
	return found, unclear


def testEveryTool():
	found, unclear = scan()
	check(not unclear, f"changes= must be written out as True or False: {unclear}")
	changing = {name for name, (_f, _l, changes, _d) in found.items() if changes}
	check(len(changing) >= 70, f"the tools that change something were all found ({len(changing)})")
	for name in WRITES_TOO:
		check(name in found, f"{name} is still a tool")
	must = changing | set(WRITES_TOO)
	missing = sorted(name for name in must if not found[name][3] and name not in PENDING)
	check(not missing, "these tools change something and do not say how they look again afterwards: " + ", ".join(
		f"{name} ({found[name][0]}:{found[name][1]})" for name in missing))
	early = sorted(name for name in PENDING if name in found and found[name][3])
	check(not early, f"these declare a read-back now and must come off PENDING: {early}")
	gone = sorted(name for name in PENDING if name not in must)
	check(not gone, f"these are on PENDING but are no tool that changes something: {gone}")
	for name, reason in PENDING.items():
		check(len(reason.split()) >= 4, f"{name} needs a reason on PENDING")


def main():
	testDeclarations()
	testCalls()
	testKeysAndTyping()
	testClicksAndOpening()
	testEveryTool()
	print(f"{done[0]} checks")
	print("OK")


if __name__ == "__main__":
	main()
