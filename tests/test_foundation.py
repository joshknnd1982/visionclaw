# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The foundation the core got for what is built on it later (docs/skillschain.md, Phase 1), each piece on its own
and then whole requests through the orchestrator with a scripted model:
- a tool may give facts beside its sentence (tools.Result), and a plain text works as before;
- steps pass values on to each other under a name (task.Slots), and plain code fills a form's field from one;
- the limits of a request have room for rounds, links and a chain (policy.Params);
- what a PowerShell script changed and what VisionClaw wrote down by itself can be recorded (claw/changes.py);
- lines that say nearly the same do not take each other's place (claw/mmr.py), in the scratchpads and in look_up;
- what looks like a secret is not written to the work sheet, the scratchpads or the log (claw/scrub.py).
Nothing here is a new thing the user can ask for. Plain Python: no NVDA and no model.

  python tests/test_foundation.py
"""
import json
import types
import os
import tempfile
import threading

import harness  # noqa: F401
from visionClaw.claw import agent, changes, debuglog, lookup, mmr, orchestrator, policy, scratchpad, scrub, tools, worksheet
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION

TEMP = tempfile.mkdtemp(prefix="visionclaw-foundation-")


def text(description, **extra):
	return dict({"type": "string", "description": description}, **extra)


class FakeRuntime:
	"""Answers model calls from a script: a function of (role, system, user) that returns a dict or text."""

	def __init__(self, script):
		self.script = script
		self.calls = []

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False, "id": "stand-in-9b" if role == VISION else "stand-in-9b-coder"}

	def oneModel(self):
		return True

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None,
			context=None):
		if cancel is not None and cancel.is_set():
			return None
		system, user = messages[0]["content"], messages[1]["content"]
		self.calls.append((role, system, user))
		answer = self.script(role, system, user)
		return answer if isinstance(answer, str) else json.dumps(answer)


# --- A tool's result: a sentence as before, or a sentence with facts beside it ---

registry = tools.Registry()
registry.add(tools.Tool("plain", "gives a sentence", lambda task, words: f"Found {words}.", {"words": text("keywords")}))
registry.add(tools.Tool("rich", "gives facts beside its sentence", lambda task: tools.Result(
	"Three lines mention the word.", data={"count": 3, "lines": ["one", "two", "three"], "exit": 0},
	changed=["the file notes.txt"], artifacts=[r"C:\Temp\found.txt"])))
registry.add(tools.Tool("empty", "a Result without a sentence", lambda task: tools.Result("")))


def failsWithFacts(task):
	raise tools.ToolError("The program ended with an error.", data={"exit": 3, "errors": ["line 2: not found"]})


registry.add(tools.Tool("failing", "fails and says how", failsWithFacts))
registry.add(tools.Tool("refusing", "fails with a sentence only", lambda task: (_ for _ in ()).throw(tools.ToolError("No."))))

task = taskModule.Task("find the word")
assert task.toolResult is None and tools.lastResult(task) is None
worked, said = registry.call(task, "plain", {"words": "the clock"})
assert worked and said == "Found the clock." and tools.lastResult(task) is None, "a plain text is as before"
worked, said = registry.call(task, "rich", {})
assert worked and said == "Three lines mention the word.", said
kept = tools.lastResult(task)
assert isinstance(kept, tools.Result) and kept.data == {"count": 3, "lines": ["one", "two", "three"], "exit": 0}
assert kept.changed == ("the file notes.txt",) and kept.artifacts == (r"C:\Temp\found.txt",) and str(kept) == said
# The call after it does not keep the facts of the call before.
worked, said = registry.call(task, "plain", {"words": "x"})
assert worked and tools.lastResult(task) is None
worked, said = registry.call(task, "empty", {})
assert worked and said == "Done.", "a Result without a sentence is said as a plain empty result is"
worked, said = registry.call(task, "failing", {})
assert not worked and said == "The program ended with an error."
assert tools.lastResult(task).data == {"exit": 3, "errors": ["line 2: not found"]}, "a failure may say how it failed"
worked, said = registry.call(task, "refusing", {})
assert not worked and said == "No." and tools.lastResult(task) is None
worked, said = registry.call(task, "nothing-like-it", {})
assert not worked and tools.lastResult(task) is None
# A stand-in for a task that takes no attributes still gets its sentence.
worked, said = registry.call(object(), "rich", {})
assert worked and said == "Three lines mention the word."
assert tools.ToolError("x").data is None and str(tools.ToolError("x")) == "x"
# A Result is plain data: a text, a dictionary, two tuples.
blank = tools.Result(None)
assert blank.text == "" and blank.data == {} and blank.changed == () and blank.artifacts == ()

# --- Slots: what one step passes on to another under a name ---

slots = taskModule.Slots()
assert not slots and len(slots) == 0 and slots.get("files") is None and not slots.has("files")
slots.set("files", ["a.txt", "  b.txt  ", ""], taskModule.NAMES, by="step 1, Listing the files")
slots.set("count", "42", taskModule.NUMBER)
slots.set("share", 0.5, taskModule.NUMBER)
slots.set("found", "yes", taskModule.BOOL)
slots.set("where", r"C:\Users\someone\Documents", taskModule.PATH)
slots.set("lines", "first line\nsecond line\n\n", taskModule.LINES, part=True)
slots.set("note", "The speech rate is 50.")
assert slots.get("files") == ("a.txt", "b.txt") and slots.get("count") == 42 and slots.get("share") == 0.5
assert slots.get("found") is True and slots.get("lines") == ("first line", "second line")
assert slots.names() == ["files", "count", "share", "found", "where", "lines", "note"] and len(slots) == 7 and slots
assert slots.slot("files").by == "step 1, Listing the files" and slots.slot("lines").part
assert slots.slot("files").text() == "a.txt\nb.txt" and slots.slot("found").text() == "yes"
# The same name again replaces what was there.
slots.set("count", 7, taskModule.NUMBER)
assert slots.get("count") == 7 and len(slots) == 7
# What is no value of its kind, has no name, or is too long is refused: nothing is cut in silence.
for name, value, kind in (
		("count", "many", taskModule.NUMBER), ("count", True, taskModule.NUMBER), ("found", "perhaps", taskModule.BOOL),
		("", "x", taskModule.TEXT), ("two words", "x", taskModule.TEXT), ("9lives", "x", taskModule.TEXT),
		("note", "x", "picture"), ("note", None, taskModule.TEXT), ("note", "x" * (taskModule.SLOT_CHARS + 1), taskModule.TEXT)):
	try:
		slots.set(name, value, kind)
		raise AssertionError(f"{name!r} = {str(value)[:20]!r} as {kind} must be refused")
	except ValueError:
		pass
assert slots.get("note") == "The speech rate is 50.", "a refused value changes nothing"
assert slots.fits("x" * taskModule.SLOT_CHARS) and not slots.fits("x" * (taskModule.SLOT_CHARS + 1))
assert slots.fits("12", taskModule.NUMBER) and not slots.fits("twelve", taskModule.NUMBER)
shown = slots.lines()
assert shown[0] == "- files (names, from step 1, Listing the files): \n  a.txt\n  b.txt", shown[0]
assert "- lines (lines, a part of something longer): \n  first line\n  second line" in shown
assert "- note (text): The speech rate is 50." in shown and "- found (bool): yes" in shown
assert slots.lines(["note", "nothing-there"]) == ["- note (text): The speech rate is 50."]
# As a field of a form takes it.
assert slots.forField("count", {"type": "integer"}) == 7 and slots.forField("count", {"type": "string"}) == "7"
assert slots.forField("files", {"type": "array"}) == ["a.txt", "b.txt"] and slots.forField("files", {"type": "string"}) == "a.txt\nb.txt"
assert slots.forField("found", {"type": "boolean"}) is True and slots.forField("found") == "yes"

# --- A form's field filled in from a slot by plain code ---

seen = {}


def readFiles(task, files, asked, why):
	seen["form"] = (files, asked, why)
	return tools.Result(f"Read {len(files.splitlines())} files.", data={"read": files.splitlines()})


reader = tools.Tool("read_files", "read the files that were found", readFiles, {
	"files": text("the files to read", auto=tools.slot("files")),
	"asked": text("what the user asked for", auto=True),
	"why": text("what to look for"),
})
assert isinstance(reader.fields["files"]["auto"], tools.FromSlot) and repr(tools.slot("files")) == "slot('files')"
# The form the engine enforces has no "auto" in it, slot or not.
assert "auto" not in json.dumps(reader.schema()) and set(reader.schema()["properties"]) == {"files", "asked", "why"}
assert reader.autoForm("read them") == {"asked": "read them"}, "without slots the field is left to whoever fills in the rest"
assert reader.autoForm("read them", taskModule.Slots()) == {"asked": "read them"}, "a slot nothing wrote fills in nothing"
assert reader.autoForm("read them", slots) == {"files": "a.txt\nb.txt", "asked": "read them"}
assert reader.autoForm("", slots) == {"files": "a.txt\nb.txt"}, "with no part, only what names a slot"

# One step through the step runner: the slot's field is code's own, the model fills in only the rest, and after a
# failure the model still does not get the slot's field.
stepRegistry = tools.Registry()
stepRegistry.add(reader)
tried = []


def formScript(role, system, user):
	tried.append(user)
	return {"why": "the word"} if len(tried) == 1 else {"asked": "read them", "why": "the word"}


runTask = taskModule.Task("read them")
runTask.slots = slots
step = taskModule.Step("Reading the files", "read_files", part="read them", recipe="read")
assert step.data == {} and step.changed == () and step.artifacts == () and step.reads == ()
from visionClaw.claw.llm import LLM  # noqa: E402
params = policy.select({"complexity": policy.SIMPLE}, policy.AUTO)
worked = agent.runStep(LLM(FakeRuntime(formScript), runTask), runTask, stepRegistry, "read them", [step], 0, params)
assert worked and seen["form"] == ("a.txt\nb.txt", "read them", "the word"), seen
assert step.status == taskModule.STEP_DONE and step.result == "Read 2 files." and step.data == {"read": ["a.txt", "b.txt"]}
assert len(tried) == 1 and "files:" not in tried[0], "the model was not asked for the field a slot fills in"

failures = []


def failsOnce(task, files, why):
	failures.append((files, why))
	if len(failures) == 1:
		raise tools.ToolError("Say what to look for in one word.", data={"tries": 1})
	return "Read them."


stepRegistry.add(tools.Tool("read_again", "read the files", failsOnce, {
	"files": text("the files to read", auto=tools.slot("files")), "why": text("what to look for")}))
asked = []


def secondScript(role, system, user):
	asked.append(user)
	if system.startswith("Another model is stuck"):
		return {"hint": "One word."}
	return {"why": "two words"} if len(asked) == 1 else {"why": "word"}


again = taskModule.Step("Reading the files", "read_again")
runTask2 = taskModule.Task("read them")
runTask2.slots = slots
assert agent.runStep(LLM(FakeRuntime(secondScript), runTask2), runTask2, stepRegistry, "read them", [again], 0, params)
assert failures == [("a.txt\nb.txt", "two words"), ("a.txt\nb.txt", "word")], failures
assert all("  files:" not in prompt for prompt in asked), "after a failure the slot's field is still code's own"
assert again.data == {}, "the facts of a try that failed do not stay with a step that then worked"

# A step that fails keeps the facts of its last try.
stepRegistry.add(tools.Tool("failing", "fails and says how", failsWithFacts))
bad = taskModule.Step("Running it", "failing")
failTask = taskModule.Task("run it")
assert not agent.runStep(LLM(FakeRuntime(lambda *a: {"hint": ""}), failTask), failTask, stepRegistry, "run it", [bad], 0, params)
assert bad.status == taskModule.STEP_FAILED and bad.data == {"exit": 3, "errors": ["line 2: not found"]}, bad.data

# A field that holds the user's own words whole (auto=True) is never rewritten by a model, also not after a failure: found
# inside NVDA on 2026-11-25, after undo_change failed the model wrote "null" for "undo that", and the answer said that
# VisionClaw had not changed that. A tool whose only field is the user's words is then not tried again. On the code
# before it, the second try had "null".
undoTries = []


def undoOnce(task, what):
	undoTries.append(what)
	raise tools.ToolError("The part that puts it back is not ready.")


stepRegistry.add(tools.Tool("undo_it", "put it back", undoOnce, {"what": text("which change to undo, in the user's words", auto=True)}))
undoStep = taskModule.Step("Putting it back", "undo_it", part="undo that", recipe="undo")
undoTask = taskModule.Task("undo that")
assert not agent.runStep(LLM(FakeRuntime(lambda *a: {"what": "null", "hint": "", "reasoning": ""}), undoTask), undoTask,
	stepRegistry, "undo that", [undoStep], 0, params)
assert undoTries == ["undo that"], undoTries
# The agent says which fields code filled in from the user's own words, for a tool's check before the step: in a recipe
# the field with the user's words; in a plan a model wrote itself, none, so that what a model wrote there is never taken
# for the user's words (the owner, 2026-12-05). On the code before it, the task said nothing.
assert undoTask.codeFilled == ("what",), getattr(undoTask, "codeFilled", None)
freeStep = taskModule.Step("Putting it back", "undo_it")
freeTask = taskModule.Task("undo that")
agent.runStep(LLM(FakeRuntime(lambda *a: {"what": "the last change", "hint": "", "reasoning": ""}), freeTask), freeTask,
	stepRegistry, "undo that", [freeStep], 0, params)
assert freeTask.codeFilled == () and undoTries[-1] == "the last change", (freeTask.codeFilled, undoTries)
# The same for a field that code reads from the step's own words (shapes.said): in a recipe the keys after "press" are
# the user's, and the agent says so, so that press_keys knows no model chose them; in a plan a model wrote itself the
# step's words are the model's, and the agent names none. On the code before it, such a field was never named.
keysPressed = []
stepRegistry.add(tools.Tool("press_keys", "press keys", lambda task, keys: keysPressed.append(keys) or f"Pressed {keys}.",
	{"keys": text("the keys")}))
keysStep = taskModule.Step("Pressing keys", "press_keys", part="press control+s", recipe="press_keys")
keysTask = taskModule.Task("press control+s")
assert agent.runStep(LLM(FakeRuntime(lambda *a: {"keys": "alt+f4", "hint": "", "reasoning": ""}), keysTask), keysTask,
	stepRegistry, "press control+s", [keysStep], 0, params)
assert keysPressed == ["control+s"] and keysTask.codeFilled == ("keys",), (keysPressed, keysTask.codeFilled)
# One field at a time, for the very smallest models: the same.
keysTask = taskModule.Task("press control+s")
assert agent.runStep(LLM(FakeRuntime(lambda *a: {"keys": "alt+f4", "hint": "", "reasoning": ""}), keysTask), keysTask,
	stepRegistry, "press control+s", [taskModule.Step("Pressing keys", "press_keys", part="press control+s", recipe="press_keys")],
	0, params._replace(oneByOne=True))
assert keysPressed[-1] == "control+s" and keysTask.codeFilled == ("keys",), (keysPressed, keysTask.codeFilled)
# Words that name no keys: a model fills the field in, and the agent names nothing.
keysTask = taskModule.Task("print this")
assert agent.runStep(LLM(FakeRuntime(lambda *a: {"keys": "control+p", "hint": "", "reasoning": ""}), keysTask), keysTask,
	stepRegistry, "print this", [taskModule.Step("Pressing keys", "press_keys", part="print this", recipe="press_keys")], 0, params)
assert keysPressed[-1] == "control+p" and keysTask.codeFilled == (), keysTask.codeFilled
# An everyday edit word alone is read by code from the notes on Windows' keys (2026-12-08): the model's alt+f4 is not used.
keysTask = taskModule.Task("save this")
assert agent.runStep(LLM(FakeRuntime(lambda *a: {"keys": "alt+f4", "hint": "", "reasoning": ""}), keysTask), keysTask,
	stepRegistry, "save this", [taskModule.Step("Pressing keys", "press_keys", part="save this", recipe="press_keys")], 0, params)
assert keysPressed[-1] == "control+s" and keysTask.codeFilled == ("keys",), (keysPressed, keysTask.codeFilled)
# A plan a model wrote itself: the step's words are the model's, so what code read from them is not named.
keysTask = taskModule.Task("tidy up")
assert agent.runStep(LLM(FakeRuntime(lambda *a: {"keys": "alt+f4", "hint": "", "reasoning": ""}), keysTask), keysTask,
	stepRegistry, "tidy up", [taskModule.Step("Pressing keys", "press_keys", part="press alt+f4")], 0, params)
assert keysPressed[-1] == "alt+f4" and keysTask.codeFilled == (), keysTask.codeFilled

# What a step found is said where the user said no to every step after it in its part: found inside NVDA on 2026-11-25,
# "Do not make them" to a whole program's fixes, and the answer was only "You said no", without what VisionClaw had
# learned of the window. On the code before it, the learning step's sentence was dropped.
outcomeRegistry = tools.Registry()
outcomeRegistry.add(tools.Tool("learn_it", "learn the window", lambda task: "", {}, looks=True, tell=tools.VERBATIM))
outcomeRegistry.add(tools.Tool("fix_it", "make the fixes", lambda task: "", {}, changes=True, tell=tools.VERBATIM))
learned = taskModule.Step("Learning the window", "learn_it", part="make this program accessible")
learned.status, learned.result = taskModule.STEP_DONE, "VisionClaw learned the window Notepad: 45 controls."
declinedFix = taskModule.Step("Making the fixes", "fix_it", part="make this program accessible")
declinedFix.status, declinedFix.result = taskModule.STEP_DONE, "You said no, so nothing was changed."
outcomeTask = taskModule.Task("make this program accessible")
outcomeTask.steps = [learned, declinedFix]
fakeOrchestrator = types.SimpleNamespace(_work=lambda task: task.steps, registry=outcomeRegistry)
told, _info, _failed = orchestrator.Orchestrator._outcome(fakeOrchestrator, outcomeTask)
assert told == ["VisionClaw learned the window Notepad: 45 controls.", "You said no, so nothing was changed."], told

# --- The work sheet shows the facts and the slots, and gives a step the slots it names ---

sheet = worksheet.Sheet(None, "read them")
steps = [step, taskModule.Step("Telling what was read", "plain", part="read them", recipe="read")]
sheet.plan(steps, ["read"])
sheet.slots = slots
written = sheet.text()
assert "Step 1 found: Read 2 files." in written and 'Step 1 facts: read: ["a.txt", "b.txt"]' in written, written
assert "## Passed on between steps" in written and "- note (text): The speech rate is 50." in written
rich = taskModule.Step("Searching", "rich")
rich.status, rich.result = taskModule.STEP_DONE, "Three lines mention the word."
rich.data, rich.changed, rich.artifacts = {"count": 3}, ("the file notes.txt",), (r"C:\Temp\found.txt",)
sheet.plan([rich], ["search"])
written = sheet.text()
assert "Step 1 facts: count: 3" in written and "Step 1 changed: the file notes.txt" in written
assert r"Step 1 made these files: C:\Temp\found.txt" in written
# A sheet without slots and steps without facts reads as it always did.
plainSheet = worksheet.Sheet(None, "x")
done = taskModule.Step("Finding", "plain")
done.status, done.result = taskModule.STEP_DONE, "Found it."
plainSheet.plan([done], ["find"])
assert "facts" not in plainSheet.text() and "Passed on" not in plainSheet.text()
assert worksheet.factsText({}) == "" and worksheet.factsText(None) == ""
assert worksheet.factsText({"long": "x" * 500}).startswith("long: xxx") and len(worksheet.factsText({"long": "x" * 500})) < 260

# What a step is given: the slots it names, after what the steps before it found; none where it names none.
first = taskModule.Step("Listing the files", "plain", part="read them", recipe="read")
first.status, first.result = taskModule.STEP_DONE, "Two files."
second = taskModule.Step("Reading the files", "read_files", part="read them", recipe="read")
given = worksheet.feed([first, second], 1, slots=slots)
assert given == "1. Listing the files: Two files.", "a step that names no slot is given none: " + given
second.reads = ("files", "note", "missing")
given = worksheet.feed([first, second], 1, slots=slots)
assert given == ("1. Listing the files: Two files.\nPassed on from the steps before:\n"
	"- files (names, from step 1, Listing the files): \n  a.txt\n  b.txt\n- note (text): The speech rate is 50."), given
assert worksheet.feed([first, second], 1) == "1. Listing the files: Two files.", "and none without slots"
second.reads = ("missing",)
assert worksheet.feed([first, second], 1, slots=slots) == "1. Listing the files: Two files."

# --- The limits of a request have room for rounds, links and a chain ---

limits = policy.select({"complexity": policy.SIMPLE}, policy.AUTO)
assert limits.maxRounds == policy.MAX_ROUNDS == 6 and limits.maxLinks == policy.MAX_LINKS == 10 and limits.chain is False
assert limits.maxSteps == 4 and limits.oneByOne is False and limits.oneModel is False
assert policy.Params._fields[-5:] == ("oneByOne", "oneModel", "maxRounds", "maxLinks", "chain")
for complexity, most in ((policy.SIMPLE, 4), (policy.MODERATE, 6), (policy.COMPLEX, 8)):
	usual = policy.select({"complexity": complexity}, policy.AUTO)
	chained = policy.select({"complexity": complexity, "chain": True}, policy.AUTO)
	assert usual.maxSteps == most and not usual.chain
	assert chained.chain and chained.maxSteps == policy.CHAIN_STEPS == 20
	# A chain gets more steps and nothing else: every other limit is that of its level.
	assert chained._replace(maxSteps=most, chain=False) == usual
assert limits._replace(oneByOne=True, oneModel=True, maxRounds=3).maxRounds == 3

# --- What a PowerShell script changed, and what VisionClaw wrote down by itself, can be recorded ---

log = changes.ChangeLog(os.path.join(TEMP, "changes.json"))
log.add("speech.rate", "speech rate", 50, 70, "50", "70", "talk faster")
assert changes.kindOf(log.pending()[0]) == ""
made = log.addPs("file", "notes.txt", "", r"C:\Users\someone\notes.txt", "not there", "in Documents",
	{"how": "remove", "path": r"C:\Users\someone\notes.txt"}, "make a text file called notes")
assert made["setting"] == "ps:file" and made["label"] == "the file notes.txt" and made["target"] == "notes.txt"
assert made["putBack"] == {"how": "remove", "path": r"C:\Users\someone\notes.txt"}
assert changes.kindOf(made) == changes.PS == "ps:"
# Only what can be put back is recorded.
assert log.addPs("process", "notepad", "running", "closed", "running", "closed", None) is None
assert log.addPs("process", "notepad", "running", "closed", "running", "closed", {}) is None
assert len(log.pending()) == 2
learned = log.addLearned("a memory", "memories", "prefers-built-in-tools", "You like the built-in tool better than a download.",
	"You chose the built-in tool 3 times on 2 days.", "find the lines that mention NVDA")
assert learned["setting"] == "learn:a memory" and changes.kindOf(learned) == changes.LEARN == "learn:"
assert learned["store"] == "memories" and learned["id"] == "prefers-built-in-tools"
assert learned["text"] == learned["new"] == "You like the built-in tool better than a download."
assert learned["evidence"] == "You chose the built-in tool 3 times on 2 days."
listed = log.text().splitlines()
assert listed[0].startswith(
	"VisionClaw wrote down by itself, as a memory: You like the built-in tool better than a download, on "), listed[0]
assert listed[1].startswith("The file notes.txt: from not there to in Documents, on "), listed[1]
assert listed[2].startswith("Speech rate: from 50 to 70, on "), listed[2]
# Kept between sessions as they were recorded, and marked undone like any other change.
again = changes.ChangeLog(os.path.join(TEMP, "changes.json"))
kinds = [changes.kindOf(change) for change in again.pending()]
assert kinds == ["learn:", "ps:", ""], kinds
assert again.pending()[1]["putBack"]["how"] == "remove"
again.markUndone(again.pending()[0])
assert [changes.kindOf(change) for change in again.pending()] == ["ps:", ""]
# "Undo that" means the newest; words that name a thing choose it.
chosen, reason = changes.choose("undo that", again.pending(), lambda change: set(change["label"].split()))
assert reason is None and chosen["setting"] == "ps:file"
assert changes.kindOf({}) == "" and changes.kindOf({"setting": "file:make"}) == "file:" and changes.kindOf(None) == ""
# What one request changed at once is put back at once, and only that (found inside NVDA on 2026-11-25: "turn on dark
# mode" set two values with one script, and "undo that" put back one). Two changes recorded in the same tick of the clock
# are told apart by what they changed: marking one undone leaves the other (on the code before it, both were marked).
pair = changes.ChangeLog(os.path.join(TEMP, "pair.json"))
pair.addPs("registry", "HKCU:\\Test\\Apps", "1", "0", "1", "0", {"how": "registry"}, "turn on dark mode")
pair.addPs("registry", "HKCU:\\Test\\System", "1", "0", "1", "0", {"how": "registry"}, "turn on dark mode")
with open(os.path.join(TEMP, "pair.json"), encoding="utf-8") as f:
	stored = json.load(f)
for entry in stored if isinstance(stored, list) else stored.get("changes", []):
	entry["time"] = 1000.0
with open(os.path.join(TEMP, "pair.json"), "w", encoding="utf-8") as f:
	json.dump(stored, f)
pair = changes.ChangeLog(os.path.join(TEMP, "pair.json"))
assert [change["target"] for change in changes.together(pair.pending())] == ["HKCU:\\Test\\System", "HKCU:\\Test\\Apps"]
pair.markUndone(pair.pending()[0])
assert [change["target"] for change in pair.pending()] == ["HKCU:\\Test\\Apps"], pair.pending()
assert changes.together([]) == [] and len(changes.together([{"setting": "x", "request": "", "time": 1}, {"setting": "x", "request": "", "time": 1}])) == 1

# --- Lines that say nearly the same do not take each other's place ---

assert mmr.alike(mmr.words("press the tab key"), mmr.words("press the tab key")) == 1.0
assert mmr.alike(mmr.words("alpha beta"), mmr.words("gamma delta")) == 0.0 and mmr.alike(frozenset(), mmr.words("x y z")) == 0.0
assert mmr.repeats(mmr.words("one two three"), mmr.words("one two three"))
assert not mmr.repeats(mmr.words("the save button is in the toolbar"), mmr.words("the print button is in the menu")), "sharing words is not saying the same"
assert mmr.FLOOR == 0.8 and mmr.WEIGHT > 1 - scratchpad.RELATIVE, "in the scratchpads a repeat comes after every line that says something else"
SAVE = "In Space Trader the Save button is the third button of the toolbar."
SAVE_AGAIN = "In Space Trader the Save button is the third button of the toolbar, it says."
LOAD = "The Load button opens the list of saved games."
MAP = "The map is opened with the M key."
# The best stays first; the repeat gives way to what says something else; nothing is lost where there is room.
assert mmr.order([3.0, 2.9, 2.0, 1.5], [SAVE, SAVE_AGAIN, LOAD, MAP], 2) == [0, 2]
assert mmr.order([3.0, 2.9, 2.0, 1.5], [SAVE, SAVE_AGAIN, LOAD, MAP]) == [0, 2, 3, 1]
assert mmr.order([3.0, 2.9, 2.0, 1.5], [SAVE, SAVE_AGAIN, LOAD, MAP], 3) == [0, 2, 3]
# A long document's passages: each pair of lines is compared once, never anew for every line taken (until 2026-12-21 a
# question about a document of 450,000 characters compared them hundreds of millions of times).
_many = [f"passage {at} says that thing {at % 40} is kept in room {at % 7}" for at in range(200)]
_compared, _repeats = [0], mmr.repeats


def _counted(*args):
	_compared[0] += 1
	return _repeats(*args)


mmr.repeats = _counted
try:
	_long = mmr.order([200.0 - at for at in range(200)], _many)
finally:
	mmr.repeats = _repeats
assert sorted(_long) == list(range(200)) and _compared[0] <= 200 * 199 // 2, _compared[0]
# Lines that only share words keep the order of their scores, whatever the scores are.
assert mmr.order([3.0, 2.9, 2.0, 1.5], [SAVE, "The Save button has the key Control+S.", LOAD, MAP]) == [0, 1, 2, 3]
assert mmr.order([1.0, 5.0, 3.0], ["a b c", "d e f", "g h i"]) == [1, 2, 0]
assert mmr.order([2.0, 2.0, 2.0], ["aaa bbb", "ccc ddd", "eee fff"]) == [0, 1, 2], "among equals the earlier stays first"
assert mmr.order([], []) == [] and mmr.order([1.0], ["x"]) == [0] and mmr.order([1.0, 2.0], ["x", "y"], 0) == []
assert mmr.order([0.0, 0.0], ["same words here", "same words here"]) == [0, 1]
# With the floor above 1 nothing is a repeat: the order of the scores, as before there was this.
assert mmr.order([3.0, 2.9, 2.0], [SAVE, SAVE_AGAIN, LOAD], floor=2.0) == [0, 1, 2]
# A repeat that fits as well as the best still comes after a line that fits half as well and says something else.
assert mmr.order([3.0, 3.0, 1.5], [SAVE, SAVE_AGAIN, LOAD]) == [0, 2, 1]
# Items that come in an order of their own: the repeat goes behind the rest, the others keep their order.
assert mmr.spread([SAVE, SAVE_AGAIN, LOAD, MAP]) == [0, 2, 3, 1] and mmr.spread([SAVE, SAVE_AGAIN, LOAD, MAP], 2) == [0, 2]
assert mmr.spread([SAVE, LOAD, MAP]) == [0, 1, 2] and mmr.spread([]) == [] and mmr.spread([SAVE, SAVE], 5) == [0, 1]
assert mmr.spread([SAVE, SAVE_AGAIN, LOAD], floor=2.0) == [0, 1, 2]

# The scratchpads: of two lines that say nearly the same, the second gives way to a third that says something else.
notes = [
	scratchpad.Note(SAVE, scratchpad.BY_MODEL, "spacetrader", when=300),
	scratchpad.Note(SAVE_AGAIN, scratchpad.BY_MODEL, "spacetrader", when=200),
	scratchpad.Note("The Save button of the toolbar asks for a name before it saves the game.", scratchpad.BY_MODEL, "spacetrader", when=100),
]
ranked = scratchpad.rank("where is the save button of the toolbar", notes, "spacetrader", 2)
assert [note.text for note in ranked] == [notes[0].text, notes[2].text], [note.text for note in ranked]
assert len(scratchpad.rank("where is the save button of the toolbar", notes, "spacetrader", 3)) == 3, "with room, all three"
# Lines that do not repeat each other come as they always did: by how well they fit.
others = [
	scratchpad.Note("The Save button is the third button of the toolbar.", scratchpad.BY_MODEL, "spacetrader", when=300),
	scratchpad.Note("The toolbar has a Save button and a Load button.", scratchpad.BY_MODEL, "spacetrader", when=200),
	scratchpad.Note("The map is opened with the M key.", scratchpad.BY_MODEL, "spacetrader", when=100),
]
ranked = scratchpad.rank("where is the save button of the toolbar", others, "spacetrader", 2)
assert [note.text for note in ranked] == [others[0].text, others[1].text], [note.text for note in ranked]

# look_up: a passage that repeats one already chosen gives way to another source's passage.
FIRST = "Press NVDA+T to hear the title of the window that is in front."
REPEAT = "Press NVDA+T to hear the title of the window that is in front now."
TWICE = "Pressing NVDA+T twice spells the title of the window, and three times copies the title."
REPEATS = [lookup.Passage(lookup.NVDA, "The title of the window", said, "NVDA's user guide") for said in (FIRST, REPEAT, TWICE)]
QUESTION = "how do I hear the title of the window"
found = lookup.about(QUESTION, REPEATS, limit=2)
# The best comes first, as before; the passage that repeats it gives way to the one that says something else.
assert [passage.text for passage in found] == [FIRST, TWICE], [passage.text for passage in found]
assert [passage.text for passage in lookup.about(QUESTION, REPEATS, limit=3)] == [FIRST, REPEAT, TWICE], "with room, all three, in their order"
mmrFloor, mmr.FLOOR = mmr.FLOOR, 2.0
try:
	# Turned off, as it was before: the two that say the same took both places.
	assert [passage.text for passage in lookup.about(QUESTION, REPEATS, limit=2)] == [FIRST, REPEAT]
	ranked = scratchpad.rank("where is the save button of the toolbar", notes, "spacetrader", 2)
	assert [note.text for note in ranked] == [notes[0].text, notes[1].text]
finally:
	mmr.FLOOR = mmrFloor

# --- What looks like a secret is not written to the disk ---

# The work sheet: [hidden] in the file, and the file says so; what a step is fed comes from memory and is whole.
work = os.path.join(TEMP, "work")
secretSheet = worksheet.Sheet(work, "what does the script print")
printed = taskModule.Step("Running the script", "plain", part="what does the script print", recipe="run")
printed.status, printed.result = taskModule.STEP_DONE, "The script printed: password=hunter2 and nothing else."
after = taskModule.Step("Telling", "plain", part="what does the script print", recipe="run")
secretSheet.plan([printed, after], ["run"])
onDisk = open(secretSheet.path, encoding="utf-8").read()
assert "hunter2" not in onDisk and "password=[hidden] and nothing else." in onDisk, onDisk
assert onDisk.rstrip().endswith("VisionClaw hid one thing here that looked like a secret, such as a password or a token, and wrote [hidden] instead.")
assert "hunter2" in secretSheet.feed([printed, after], 1), "the step after it is given the result as it is"
assert "hunter2" in secretSheet.text(), "the sheet in memory is not changed"
secretSheet.close()
# A sheet with no secret is written as it always was.
calm = worksheet.Sheet(work, "what time is it")
assert "hid" not in open(calm.path, encoding="utf-8").read() and "[hidden]" not in open(calm.path, encoding="utf-8").read()
calm.close()

# The scratchpads: the models' and VisionClaw's own lines are scrubbed in the file; the user's own lines are not.
pads = scratchpad.Pads(os.path.join(TEMP, "scratchpads"))
pad = scratchpad.Pad(scratchpad.LEARNING, "spacetrader", path=os.path.join(TEMP, "scratchpads", "learned", "spacetrader.md"))
pad.add(scratchpad.Note("The server asks for token=abc123def456 when it starts.", scratchpad.BY_MODEL, "spacetrader"))
pad.add(scratchpad.Note("My wifi password is: Sunny-Day-42", scratchpad.BY_YOU, "spacetrader"))
pad.add(scratchpad.Note("The Save button is the third button of the toolbar.", scratchpad.BY_VISIONCLAW, "spacetrader"))
fileText, hidden = scratchpad.fileText(pad)
assert hidden == 1 and "abc123def456" not in fileText and "token=[hidden] when it starts." in fileText, fileText
assert "My wifi password is: Sunny-Day-42" in fileText, "what the user wrote down is written as they said it"
assert "The Save button is the third button of the toolbar." in fileText
assert pad.notes[0].text.endswith("token=abc123def456 when it starts."), "the scratchpad in memory is not changed"
debuglog.start(os.path.join(TEMP, "logs"))
pads._write(pad)
onDisk = open(pad.path, encoding="utf-8").read()
assert "abc123def456" not in onDisk and "Sunny-Day-42" in onDisk
read = scratchpad.Pad.parse(onDisk, scratchpad.LEARNING, pad.path)
assert [note.by for note in read.notes] == [scratchpad.BY_MODEL, scratchpad.BY_YOU, scratchpad.BY_VISIONCLAW]
assert "token=[hidden]" in read.notes[0].text, "the line reads back whole, with [hidden] where the secret was"
assert "looked like a secret" in debuglog.tail(5) and "your own lines there are written as you said them" in debuglog.tail(5)
# The descriptions: what a model described is scrubbed, a question the user asked is not.
described = scratchpad.Pad(scratchpad.DESCRIBED)
described.descriptions.append((1000.0, "the screen", "A sign-in page. It shows password: Tr0ub4dor in plain text.", "chrome",
	[("is my password: Tr0ub4dor shown", "Yes, the page shows password: Tr0ub4dor.")]))
fileText, hidden = scratchpad.fileText(described)
assert hidden == 2 and "Question: is my password: Tr0ub4dor shown" in fileText, fileText
assert "It shows password: [hidden] in plain text." in fileText and "Answer: Yes, the page shows password: [hidden]" in fileText

# The log: [hidden] in the entry, which says that something was hidden; nothing else of it is cut.
long = "y" * 30000
debuglog.log("tool", f"The script printed api_key=abcd1234efgh5678 and then {long} the end")
tail = debuglog.tail(3)
assert "abcd1234efgh5678" not in tail and "api_key=[hidden] and then " + long + " the end" in tail
assert "(VisionClaw hid one thing here that looked like a secret, such as a password or a token, and wrote [hidden] instead.)" in tail
debuglog.log("tool", "Press the key NVDA+T. maxTokens=120. SHA-256: " + "ab" * 32)
tail = debuglog.tail(1)
assert "NVDA+T" in tail and "maxTokens=120" in tail and "ab" * 32 in tail and "hid" not in tail, "what is no secret is written as it is"
debuglog.error("tool", "It failed with password=hunter2", ValueError("token=zyx987wvu654"))
tail = debuglog.tail(6)
assert "hunter2" not in tail and "zyx987wvu654" not in tail and "VisionClaw hid 2 things here" in tail, tail
debuglog.stop()

# --- Whole requests: nothing the user hears changes, and a tool's facts and the slots reach the sheet ---


def makeRegistry(state):
	reg = tools.Registry()

	def find(task, words):
		# A tool that passes something on under a name, and gives facts beside its sentence.
		task.slots.set("setting", "speech.rate", by="step 1, Finding the setting")
		return tools.Result("speech.rate: speech: rate. Now: 50. Allowed: a number from 0 to 100.", data={"now": 50})

	def setIt(task, setting, value):
		state["set"] = (setting, value)
		state["sheet"] = task.sheet.text()
		return tools.Result(f"Speech rate was 50 and is now {value}.", data={"was": 50, "now": int(value)}, changed=["the speech rate"])

	reg.add(tools.Tool("find_setting", "find an NVDA setting by words", find, {"words": text("keywords", auto=True)},
		looks=True, title="Finding the setting"))
	reg.add(tools.Tool("set_setting", "change an NVDA setting", setIt, {
		"setting": text("the id from find_setting", auto=tools.slot("setting")), "value": text("the new value"),
	}, changes=True, before="find_setting", title="Changing the setting"))
	reg.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
	return reg


def script(role, system, user):
	if system.startswith("You choose how VisionClaw"):
		return {"choice": "change_setting"}
	if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader, helping"):
		assert "setting:" not in user.split("Tool: set_setting")[-1], "the model is not asked for the field the slot fills in"
		return {"value": "70"}
	raise AssertionError("unexpected prompt: " + system[:60])


state = {}
orch = orchestrator.Orchestrator(FakeRuntime(script), makeRegistry(state), lambda question, options: 0, lambda: "Program: notepad.")
orch.workFolder = os.path.join(TEMP, "work2")
whole = taskModule.Task("Set the speech rate to 70")
orch.run(whole)
assert whole.state == taskModule.DONE and whole.answer == "Speech rate was 50 and is now 70.", (whole.state, whole.answer)
assert state["set"] == ("speech.rate", "70"), "the id came from the slot, by plain code"
assert [s.data for s in whole.steps[:2]] == [{"now": 50}, {"was": 50, "now": 70}] and whole.steps[1].changed == ("the speech rate",)
assert whole.slots.get("setting") == "speech.rate"
assert "Step 1 facts: now: 50" in state["sheet"] and "## Passed on between steps" in state["sheet"], state["sheet"]
assert "- setting (text, from step 1, Finding the setting): speech.rate" in state["sheet"]
assert os.listdir(os.path.join(TEMP, "work2")) == [], "the work sheet is deleted when the request ends, as before"

# What a command or a program wrote is said as it was written: its lines stay lines, and no sign is taken for Markdown. Found on
# 2026-12-22 by reading the code before the owner ran ipconfig: git branch lost the star that marks the branch, and __init__.py its lines.
WROTE = "  dev\n* main\n# branch.head main\n\n- 3 `x` __init__.py  \n**/*.py"
output = makeRegistry(state)
output.add(tools.Tool("set_setting2", "", lambda task: "", {}))
output.get("set_setting").fn = lambda task, setting, value: tools.Result(WROTE, data={"asWritten": True})
output.get("set_setting").tell = tools.VERBATIM
orch = orchestrator.Orchestrator(FakeRuntime(script), output, lambda question, options: 0, lambda: "Program: notepad.")
orch.workFolder = os.path.join(TEMP, "work3")
whole = taskModule.Task("Set the speech rate to 70")
orch.run(whole)
assert whole.answer.startswith("dev\n* main\n# branch.head main\n- 3 `x` __init__.py\n**/*.py"), whole.answer

print("OK")
