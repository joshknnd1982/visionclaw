# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The evidence of a request (claw/curator.py): what it was and did, how it went, what the user was asked and chose,
where they were and with which model; gathered by plain code from the task, kept in memory for the last few
requests, and never written to the disk. Whole requests go through the orchestrator with a scripted model.
Nothing is learned from it yet: this is only the record.

  python tests/test_curator.py
"""
import json
import os
import tempfile

import harness  # noqa: F401
from visionClaw.claw import curator, orchestrator, tools
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION

DATA = tempfile.mkdtemp(prefix="visionclaw-curator-")


class FakeRuntime:
	def __init__(self, script):
		self.script = script

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False, "id": "qwen-stand-in-9b" if role == VISION else "coder-stand-in-1.5b"}

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None,
			context=None):
		if cancel is not None and cancel.is_set():
			return None
		answer = self.script(role, messages[0]["content"], messages[1]["content"])
		return answer if isinstance(answer, str) else json.dumps(answer)


def text(description, **extra):
	return dict({"type": "string", "description": description}, **extra)


def makeRegistry(state):
	reg = tools.Registry()

	def setIt(task, setting, value):
		if setting != "speech.rate":
			raise tools.ToolError(f"There is no setting with the id {setting}. Copy an id exactly from find_setting.")
		state["rate"] = value
		return tools.Result(f"Speech rate was 50 and is now {value}.", data={"was": 50}, changed=["the speech rate"])

	reg.add(tools.Tool("find_setting", "find an NVDA setting by words",
		lambda task, words: "speech.rate: speech: rate. Now: 50. Allowed: a number from 0 to 100.",
		{"words": text("keywords", auto=True)}, looks=True, title="Finding the setting"))
	reg.add(tools.Tool("set_setting", "change an NVDA setting", setIt, {
		"setting": text("the id from find_setting"), "value": text("the new value"),
	}, changes=True, before="find_setting", title="Changing the setting"))
	reg.add(tools.Tool("look_up", "ask NVDA, the program, the window and Windows about a question",
		lambda task, question: "From NVDA: title: Reports the title of the window. Keys: NVDA+t.",
		{"question": text("the question", auto=True)}, looks=True, title="Asking NVDA, the program, the window and Windows"))
	reg.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
	return reg


def script(forms=(), choices=("change_setting",), otherChoices=None):
	forms = list(forms)
	chosen = {VISION: list(choices), CODER: list(otherChoices if otherChoices is not None else choices)}

	def run(role, system, user):
		if system.startswith("You choose how VisionClaw"):
			mine = chosen[role]
			return {"choice": mine.pop(0) if len(mine) > 1 else mine[0]}
		if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader, helping"):
			return forms.pop(0)
		if system.startswith("Another model is stuck"):
			return {"hint": "Use the id speech.rate exactly."}
		if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader. Answer"):
			return "Press NVDA+T to hear the window title."
		raise AssertionError("unexpected prompt: " + system[:60])
	return run


GOOD = {"setting": "speech.rate", "value": "70"}
BAD = {"setting": "speech_rate", "value": "70"}


def makeOrchestrator(userChoices=(), **scripted):
	state, asked = {}, []
	userChoices = list(userChoices)

	def askUser(question, options):
		asked.append((question, options))
		return userChoices.pop(0) if userChoices else None

	orch = orchestrator.Orchestrator(FakeRuntime(script(**scripted)), makeRegistry(state), askUser, lambda: "Program: notepad.")
	orch.workFolder = os.path.join(DATA, "work")
	orch.program = lambda: "notepad"
	orch.facts = lambda: {"web": False}
	return orch, state, asked


def run(request, **options):
	orch, state, asked = makeOrchestrator(**options)
	task = taskModule.Task(request)
	orch.run(task)
	return orch, task, state, asked


# --- A request that went well: what it was, what was done, with which models, where ---
orch, task, state, asked = run("Please set the speech rate to 70 percent", forms=[GOOD])
assert task.state == taskModule.DONE and len(orch.evidence) == 1
evidence = orch.evidence.last()
assert evidence.said == "Please set the speech rate to 70 percent", "the user's own words, whole"
assert evidence.request == task.request and evidence.recipes == ["change_setting"] and evidence.how == "agreed", (evidence.recipes, evidence.how)
assert [(step["tool"], step["status"]) for step in evidence.steps][:2] == [("find_setting", "done"), ("set_setting", "done")], evidence.steps
assert evidence.steps[2]["tool"] == tools.ANSWER and len(evidence.steps) == 3
found, changed = evidence.steps[0], evidence.steps[1]
assert found["looks"] and not found["changes"] and changed["changes"] and not changed["looks"]
assert found["result"].startswith("speech.rate: speech: rate.") and found["part"] == task.request and found["recipe"] == "change_setting"
assert changed["data"] == {"was": 50} and changed["changed"] == ("the speech rate",), "what the tool gave beside its sentence"
assert evidence.tools()[:2] == ["find_setting", "set_setting"] and evidence.changedSomething()
assert evidence.went is True and evidence.state == taskModule.DONE and evidence.categories == []
assert evidence.models == {"one": False, "lead": "qwen-stand-in-9b", "other": "coder-stand-in-1.5b"}, evidence.models
assert evidence.program == "notepad" and evidence.where == {"web": False}
assert evidence.asked == [] and evidence.tried == [] and evidence.answered == "" and evidence.corrects == ""
assert evidence.rounds == [] and evidence.links == [] and evidence.slots == []

# --- A step that fails: what went wrong is sorted by plain code, and what the user chose is kept ---
orch, task, state, asked = run("Set the speech rate to 70 percent", forms=[BAD] * 4, userChoices=[orchestrator.SKIP])
evidence = orch.evidence.last()
assert task.state == taskModule.DONE and "rate" not in state
failed = [step for step in evidence.steps if step["tool"] == "set_setting"][0]
assert failed["status"] == "skipped" and failed["category"] == "bad-form", failed
assert evidence.categories == ["bad-form"] and evidence.went is False and not evidence.changedSomething()
question, choice = evidence.asked[0]
assert "did not work" in question and choice == "Skip this step and go on", evidence.asked
assert evidence.chose("did not work") == "Skip this step and go on" and evidence.chose("nothing like it") is None

# --- The models do not agree and the user decides: the question and the choice in words ---
orch, task, state, asked = run("Make NVDA talk faster", forms=[GOOD], choices=["change_setting"], otherChoices=["explain_keys"],
	userChoices=[0])
evidence = orch.evidence.last()
assert task.state == taskModule.DONE and evidence.how == "user", evidence.how
assert len(evidence.asked) == 1 and "do not agree" in evidence.asked[0][0]
assert evidence.asked[0][1] == "As the vision model suggests: change an NVDA setting", evidence.asked
# The user cancels: said no to all of it, so nothing can be said about how it went, and no choice was made in words.
orch, task, state, asked = run("Make NVDA talk faster", choices=["change_setting"], otherChoices=["explain_keys"], userChoices=[2])
evidence = orch.evidence.last()
assert task.state == taskModule.CANCELLED and evidence.state == taskModule.CANCELLED and evidence.went is None
assert evidence.asked[0][1] == "Cancel. I will ask in a different way." and evidence.steps == []
# No answer to the question at all (the window was closed): the question is kept, with no choice.
orch, task, state, asked = run("Make NVDA talk faster", choices=["change_setting"], otherChoices=["explain_keys"], userChoices=[])
assert orch.evidence.last().asked[0][1] is None

# --- Kept for the last few requests only, the newest first, in memory only ---
orch, state, asked = makeOrchestrator(forms=[GOOD] * 20)
for number in range(curator.RECENT + 3):
	orch.run(taskModule.Task(f"Set the speech rate to {40 + number} percent"))
assert len(orch.evidence) == curator.RECENT == 8
kept = orch.evidence.items()
assert kept[0].said == "Set the speech rate to 50 percent" and kept[-1].said == "Set the speech rate to 43 percent"
assert orch.evidence.last() is kept[0]
# Nothing of it is on the disk: the work sheets are deleted, and no other file was made.
left = [os.path.join(folder, name) for folder, _folders, names in os.walk(DATA) for name in names]
assert left == [], left
orch.evidence.clear()
assert len(orch.evidence) == 0 and orch.evidence.last() is None and orch.evidence.items() == []

# --- Gathering never changes the task, and never ends a request ---
bare = curator.gather(object())
assert bare.request == "" and bare.steps == [] and bare.went is None and bare.models == {} and bare.slots == []


class Broken:
	"""A task whose steps cannot be read."""
	request = "x"

	@property
	def steps(self):
		raise RuntimeError("no steps")


recent = curator.Recent(2)
assert curator.keep(recent, Broken()) is None and len(recent) == 0, "a fault here is no fault of the request"
assert curator.keep(recent, taskModule.Task("one")) is not None and curator.keep(recent, taskModule.Task("two")) is not None
curator.keep(recent, taskModule.Task("three"))
assert [item.request for item in recent.items()] == ["three", "two"]
# The ways of looking that were tried, and the way that answered where another was tried first.
tried = taskModule.Task("what is in the system tray")
tried.tried = [("what is in the system tray", "describe", "read_place")]
step = taskModule.Step("Reading the place", "read_place", part=tried.request, recipe="read_place")
step.status, step.result = taskModule.STEP_DONE, "The system tray has 4 icons."
tried.steps = [step]
tried.slots.set("icons", ["Dropbox", "Volume"], taskModule.NAMES)
evidence = curator.gather(tried, when=12.5, program="explorer")
assert evidence.tried == [("what is in the system tray", "describe", "read_place")] and evidence.answered == "read_place"
assert evidence.went is True and evidence.when == 12.5 and evidence.program == "explorer" and evidence.slots == ["icons"]
assert evidence.steps[0]["looks"] is False and evidence.steps[0]["changes"] is False, "without the tools, nothing is said of them"
# A correction of the request before, and how the words were understood.
corrected = taskModule.Task("open the calculator")
corrected.original, corrected.corrects, corrected.understood = "no, I meant the calculator", "open the calendar", "open the calculator"
evidence = curator.gather(corrected)
assert evidence.said == "no, I meant the calculator" and evidence.corrects == "open the calendar" and evidence.understood == "open the calculator"

print("OK")
