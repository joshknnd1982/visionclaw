# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Other ways before the user is asked (claw/tries.py, the orchestrator's step loop; docs/PLAN-small-steps.md, S1).

The owner said on 2026-12-04 that when a small step did not work, "the model must try something else several times before
asking the user what to do, and each time, test, verify". He chose that another way is tried by itself only where the
read-back shows everything is as it was, and that how many ways follows the model and the computer: at least 3, up to 5.
Plain Python: stand-in tools and a scripted model; nothing on the computer is touched."""

import json
import re

import harness  # noqa: F401
from visionClaw.claw import errors, orchestrator, planner, tools, tries
from visionClaw.claw import task as taskModule

# --- Plain code ---------------------------------------------------------------------------------------------------------

assert tries.ways(None) == tries.USUAL_WAYS == 4
assert tries.ways(2.5) == tries.MAX_WAYS == 5 and tries.ways(20) == 4 and tries.ways(90) == tries.MIN_WAYS == 3
assert tries.ways("not a number") == 4

# What comes after a failure is the category's own next action (claw/errors.py).
assert tries.after("You said no, so it was not done.") is None
assert tries.after("VisionClaw does not do this: it is refused.") is None
assert tries.after("Access is denied.") is None
assert tries.after("It took too long and timed out.") is None
assert tries.after("The file is being used by another process.") == tries.AGAIN
assert tries.after("No control called Equalizer was found here.") == tries.OTHER
assert tries.after("Something odd happened.") == tries.OTHER

# Left as it was: only on evidence.
assert tries.asItWas("anything", {}, True, 0, 0)  # a tool that only looks changes nothing
assert tries.asItWas("No control called X was found. Nothing was changed.", {}, False, 3, 3)
assert tries.asItWas("No choice called klingon came up. It was put back to UTF-8, so nothing was changed.", {}, False, 3, 3)
assert tries.asItWas("The change is not there.", {tries.AS_IT_WAS: True}, False, 3, 3)
assert tries.asItWas("Nothing was clicked.", {}, False, None, None)  # the list of changes cannot be read: not held against
assert not tries.asItWas("Nothing was changed.", {}, False, 3, 4)  # but something was put on the list of changes
assert not tries.asItWas("The control could not be set.", {}, False, 3, 3)  # says nothing about what was left
assert not tries.asItWas("The script stopped part way.", {}, False, 3, 3)

# Which jobs another way may be: what the words point to, the one they point to first, never one tried or with tries of
# its own.
available = ["set_control", "change_setting", "click", "ps_look", "describe"]
assert tries.candidates("change_setting", ["set_control"], {"set_control", "change_setting", "click", "ps_look"},
	available) == ["change_setting", "click"]
assert tries.candidates("set_control", ["set_control"], {"set_control"}, available) == []

assert tries.triedText(["set a named control"]) == ""
assert tries.triedText(["a", "b", "c"]) == "VisionClaw tried 3 ways: a; b; c."

# --- Whole requests -----------------------------------------------------------------------------------------------------

PART = "turn on the equalizer in this program"
# A part that only asks: its first way reads the window, and the ways its words point to are one that changes something
# and one that only looks.
QPART = "what does the equalizer say"
tries.AGAIN_WAIT = 0.0


def text(description, **extra):
	return dict({"type": "string", "description": description}, **extra)


def makeRegistry(state):
	reg = tools.Registry()

	def add(name, description, fn, fields=None, **options):
		reg.add(tools.Tool(name, description, fn, fields, **options))

	def setControl(task, asked):
		state.setdefault("ran", []).append("set_control")
		said = state["control"].pop(0) if isinstance(state.get("control"), list) else state.get("control")
		if state.get("grows"):
			state["made"] += 1  # it put something on the list of changes before it failed
		if said.startswith("OK:"):
			return said[3:]
		raise tools.ToolError(said)

	def findSetting(task, query):
		state.setdefault("ran", []).append("find_setting")
		return "speech.equalizer: Equalizer, off"

	def setSetting(task, asked):
		state.setdefault("ran", []).append("set_setting")
		said = state.get("setting", "OK:Equalizer was off and is now on.")
		if said.startswith("OK:"):
			return said[3:]
		raise tools.ToolError(said)

	def click(task, asked):
		state.setdefault("ran", []).append("click_item")
		raise tools.ToolError(state.get("click", "No item called equalizer is in this window. Nothing was clicked."))

	add("set_control", "set a named control of this program", setControl, {"asked": text("asked", auto=True)},
		changes=True, readback=tools.STATE, title="Setting the control")
	add("find_setting", "find an NVDA setting", findSetting, {"query": text("q", auto=True)}, looks=True,
		title="Finding the setting")
	add("set_setting", "change an NVDA setting", setSetting, {"asked": text("asked", auto=True)}, changes=True,
		readback=tools.STATE, title="Changing the setting")
	add("list_items", "list the items", lambda task, target: "1. Equalizer slider", {
		"target": text("where", enum=["window"], auto=lambda part: "window")}, looks=True, title="Listing the items")
	add("click_item", "click an item", click, {"asked": text("asked", auto=True)}, changes=True, readback=tools.PICTURE,
		title="Clicking")
	def readText(task, target):
		state.setdefault("ran", []).append("read_text")
		raise tools.ToolError(state.get("read", "No text was found in the window."))

	def lookUp(task, question):
		state.setdefault("ran", []).append("look_up")
		return "The equalizer is off."

	add("read_text", "read the text shown", readText, {"target": text("where", enum=["window"], auto=lambda part: "window")},
		looks=True, title="Reading the text")
	add("look_up", "look something up", lookUp, {"question": text("q", auto=True)}, looks=True, title="Looking it up")
	add(tools.ANSWER, "tell the user the result", lambda task: "")
	return reg


class Scripted:
	"""A model that chooses what the test says, and the first allowed answer in a form. small: one of the very smallest
	models, which is never asked to choose another way."""

	def __init__(self, choices, small=False):
		self.choices = list(choices)
		self.chosen = []
		self.small = small

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False, "suggest": not self.small}

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		user = messages[1]["content"]
		if not (options or {}).get("response_format"):
			return "Done."
		schema = options["response_format"]["json_schema"]["schema"]["properties"]
		if "choice" in schema:
			self.chosen.append((re.search(r'The user asked: "(.*?)"\n', user).group(1), list(schema["choice"]["enum"]), user))
			wanted = self.choices.pop(0) if self.choices else schema["choice"]["enum"][-1]
			assert wanted in schema["choice"]["enum"], (wanted, schema["choice"]["enum"])
			return json.dumps({"choice": wanted})
		if "done" in schema:
			return json.dumps({"done": True, "missing": ""})
		return json.dumps({name: (spec.get("enum") or ["x"])[0] for name, spec in schema.items()})


realHinted, realHint, realDecided = planner.hinted, planner.hint, planner.decided
hintedNow = {"set_control", "change_setting"}
questionHinted = {"read_text", "change_setting", "nvda_question"}
planner.hinted = lambda part, before=None: set(hintedNow) if part == PART else set(questionHinted) if part == QPART else (
	realHinted(part, before))
planner.hint = lambda part, before=None: "set_control" if part == PART else "read_text" if part == QPART else realHint(
	part, before)
planner.decided = lambda part, registry, before=None, facts=None: "set_control" if part == PART else "read_text" if (
	part == QPART) else realDecided(part, registry, before, facts)


def run(choices=(), small=False, waysUsual=None, request=PART, **state):
	state = dict({"made": 0}, **state)
	asked = []
	model = Scripted(choices, small)
	if waysUsual is not None:
		model.pace = type("Pace", (), {"typical": lambda self, key: waysUsual})()
		model.paceKey = lambda role: "m"
	orch = orchestrator.Orchestrator(model, makeRegistry(state), lambda question, options: asked.append(question) or 0,
		lambda: "Program: nvda. Window title: NVDA Settings.", None)
	orch.changesMade = lambda: state["made"]
	task = orch.run(taskModule.Task(request))
	return task, state, model, asked


def said(task):
	return " ".join(str(entry) for entry in task.log)


try:
	# 1. The first way finds nothing and says nothing was changed: the model chooses another way the words point to, it
	#    works, and the user is not asked. Each way is a step of its own, read back as every step is.
	task, state, model, asked = run(["change_setting"], control="No control called Equalizer was found here. "
		"Nothing was changed.")
	assert task.state == taskModule.DONE and asked == [], (asked, said(task))
	assert state["ran"] == ["set_control", "find_setting", "set_setting"], state["ran"]
	assert [choice[1] for choice in model.chosen] == [["change_setting", planner.OTHER]], model.chosen
	assert "That way did not work" in said(task) and "tries another way" in said(task), said(task)
	assert "now on" in task.answer and "No control called Equalizer" not in task.answer, task.answer
	assert [s.tool for s in task.steps if not getattr(s, "replaced", False)] == ["find_setting", "set_setting", "answer"]

	# 2. The model says no other way fits: the user is asked, as before.
	task, state, model, asked = run([planner.OTHER], control="No control called Equalizer was found here. Nothing was "
		"changed.")
	assert len(asked) == 1 and state["ran"] == ["set_control"], (asked, state["ran"])

	# 3. Nothing says that everything was left as it was: no other way; the user is asked.
	task, state, model, asked = run(["change_setting"], control="The control could not be set.")
	assert len(asked) == 1 and state["ran"] == ["set_control"] and model.chosen == [], (asked, state["ran"])

	# 4. Something was put on the list of changes while the step ran, whatever its sentence says: the user is asked.
	task, state, model, asked = run(["change_setting"], grows=True, control="No control called Equalizer was found "
		"here. Nothing was changed.")
	assert len(asked) == 1 and state["ran"] == ["set_control"], (asked, state["ran"])

	# 5. One of the very smallest models is never asked to choose: plain code takes the first way the words point to.
	task, state, model, asked = run(small=True, control="No control called Equalizer was found here. Nothing was changed.")
	assert asked == [] and model.chosen == [] and state["ran"] == ["set_control", "find_setting", "set_setting"], (
		asked, model.chosen, state["ran"])

	# 6. Every way fails: no more ways than the model and the computer allow (3 where each question is slow), and the
	#    question to the user names the ways tried.
	hintedNow = {"set_control", "change_setting", "click"}
	task, state, model, asked = run(["change_setting", "click"], waysUsual=90.0,
		control="No control called Equalizer was found here. Nothing was changed.",
		setting="No setting called Equalizer was found. Nothing was changed.")
	assert state["ran"] == ["set_control", "find_setting", "set_setting", "click_item"], state["ran"]
	assert len(asked) == 1 and "VisionClaw tried 3 ways" in asked[0], asked
	hintedNow = {"set_control", "change_setting"}

	# 7. Something that is busy, where nothing was changed, is tried once more after a short wait, and then it works.
	task, state, model, asked = run(control=["The file is being used by another process. Nothing was changed.",
		"OK:Equalizer is now on."])
	assert asked == [] and state["ran"] == ["set_control", "set_control"] and model.chosen == [], (asked, state["ran"])
	assert "now on" in task.answer, task.answer
	# 8. Busy, with nothing that says what was left: not tried again by itself; the user is asked.
	task, state, model, asked = run(control=["The file is being used by another process.", "OK:Equalizer is now on."])
	assert len(asked) == 1 and state["ran"] == ["set_control"], (asked, state["ran"])

	# 9. A part that only asks, whose way of looking found nothing: the first other way that only looks is taken by plain
	#    code, for every model, and the model is not asked; it answers, and the user is not asked. Measured on 2026-12-04
	#    (tests/eval/answers-tries*.json): asked to choose, the model said that none fits where that way had the answer.
	task, state, model, asked = run(request=QPART)
	assert set(state["ran"]) == {"read_text", "look_up"} and state["ran"][-1] == "look_up", state["ran"]
	assert model.chosen == [] and asked == [], (model.chosen, asked)
	assert "off" in task.answer or "off" in said(task), (task.answer, said(task))
	# 10. A part that changes something still has the model choose, among every way its words point to, the ways that only
	#     look included, and may say that none fits: looking is no way of doing what was asked.
	hintedNow = {"set_control", "change_setting", "nvda_question"}
	task, state, model, asked = run(["change_setting"], control="No control called Equalizer was found here. Nothing was "
		"changed.")
	assert [choice[1] for choice in model.chosen] == [["change_setting", "nvda_question", planner.OTHER]], model.chosen
	assert state["ran"] == ["set_control", "find_setting", "set_setting"] and asked == [], (state["ran"], asked)
	hintedNow = {"set_control", "change_setting"}
finally:
	planner.hinted, planner.hint, planner.decided = realHinted, realHint, realDecided

print("OK")
