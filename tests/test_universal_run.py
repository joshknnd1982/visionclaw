# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Working a task out as part of a whole request (claw/universal.py, the planner, the agreement and the orchestrator's
step loop). A part that no job fits is no longer planned ahead by a model: it becomes one step, worked out after a look
at the window in front. Plain Python: stand-in tools and a scripted model; nothing on the computer is touched.

Checked: the model that chooses is never offered the kind of request that works a task out; with the add-on's level
given, a part no job fits is worked out and no plan is written ahead; where the window in front offers nothing, it is
planned ahead after all, exactly as before; a question is never worked out; without a level (the tests and evaluation
scripts) and with the level "off" everything is as it was; how the request went is counted from what the window
showed; what worked is written on the program's scratchpad as one line, never the text that was typed.

  python tests/test_universal_run.py
"""
import json
import re

import harness  # noqa: F401
from visionClaw.claw import orchestrator, planner, planning, router, tools, universal
from visionClaw.claw import task as taskModule

PART = "make the long lines fold at the edge of this window"
QUESTION = "why are the long lines so long in this window"


def text(description, **extra):
	return dict({"type": "string", "description": description}, **extra)


def makeRegistry(state, withWork=True):
	reg = tools.Registry()

	def add(name, description, fn, fields=None, **options):
		reg.add(tools.Tool(name, description, fn, fields, **options))

	def workOut(task, asked):
		state.setdefault("ran", []).append(("work_out", asked))
		return tools.Result(state["work"]["text"], dict(state["work"]["data"], universal=True))

	def lookUp(task, question):
		state.setdefault("ran", []).append(("look_up", question))
		return "Long lines are not folded while word wrap is off."

	def look(task, question):
		state.setdefault("ran", []).append(("look", question))
		return "The window shows a document with long lines."

	def pressKeys(task, keys):
		state.setdefault("ran", []).append(("press_keys", keys))
		return "Pressed."

	if withWork:
		add(universal.TOOL, "work a task out in the window in front", workOut, {"asked": text("asked", auto=True)},
			changes=True, readback=tools.STATE, title="Working it out step by step")
	add("look_up", "look something up", lookUp, {"question": text("q", auto=True)}, looks=True, title="Looking it up")
	add("look", "look at the screen", look, {"question": text("q")}, looks=True, title="Looking at the screen")
	add("press_keys", "press keys in the program in front", pressKeys, {"keys": text("the keys")}, changes=True,
		readback=tools.STATE, precheck=tools.PLACE, title="Pressing keys")
	add(tools.ANSWER, "tell the user the result", lambda task: "")
	return reg


class Scripted:
	"""A model that says that none of the jobs fits, writes a plan of one step when asked for one, and finds no
	problem with it."""

	def __init__(self):
		self.offered, self.planned = [], 0

	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False, "small": False}

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		if not (options or {}).get("response_format"):
			return "Done."
		schema = options["response_format"]["json_schema"]["schema"]["properties"]
		if "choice" in schema:
			self.offered.append(list(schema["choice"]["enum"]))
			return json.dumps({"choice": planner.OTHER})
		if "steps" in schema:
			self.planned += 1
			allowed = schema["steps"]["items"]["properties"]["tool"]["enum"]
			assert universal.TOOL not in allowed, allowed
			return json.dumps({"steps": [{"tool": "look", "detail": "look at the window"}]})
		if "done" in schema:
			return json.dumps({"done": True, "missing": ""})
		if "agrees" in schema or "ok" in schema or "fine" in schema:
			return json.dumps({name: True if spec.get("type") == "boolean" else "" for name, spec in schema.items()})
		return json.dumps({name: (spec.get("enum") or [True if spec.get("type") == "boolean" else "x"])[0]
			for name, spec in schema.items()})


class Pads:
	"""A stand-in for the scratchpads: it keeps what is learned for a program."""

	def __init__(self):
		self.learned = []

	def active(self):
		return None

	def learn(self, where, line, by, source):
		self.learned.append((where, line))
		return line

	def judge(self, given, went):
		return []


def run(request=PART, level="task", withWork=True, pads=None, **work):
	state = {"work": {"text": work.get("text", "Step 1: pressed View menu item. Step 2: pressed Word wrap menu item. That did it, as far as the window shows."),
		"data": work.get("data", {"nothing": False, "reached": True, "steps": [{}, {}], "route": "To fold: press View, then press Word wrap.",
			"broke": None, "declined": False})}}
	asked = []
	model = Scripted()
	orch = orchestrator.Orchestrator(model, makeRegistry(state, withWork), lambda question, options: asked.append(question) or 0,
		lambda: "Program: notepad. Window title: Untitled - Notepad.", None)
	if level is not None:
		orch.workLevel = lambda: level
	if pads is not None:
		orch.pads = pads
		orch.learning = lambda: True
		orch.subject = lambda: "notepad"
	task = orch.run(taskModule.Task(request))
	return task, state, model, asked


def ran(state):
	return [name for name, _what in state.get("ran", [])]


# The kind of request that works a task out is a kind like any other for the code, and no model is ever offered it:
# no words point to it, the router closes it, and where everything is offered once, it is left out.
reg = makeRegistry({})
assert planner.WORK in planner.available(reg) and planner.label(planner.WORK).startswith("work it out step by step")
for words in (PART, "open notepad", "turn up the speech rate", "do something useful", "work it out step by step"):
	assert planner.WORK not in planner.offered(words, reg), words
	assert planner.WORK not in planner.hinted(words), words
	assert planner.hint(words) != planner.WORK, words
assert planner.fitted(planner.WORK, PART, planner.OTHER) == planner.OTHER
assert planner.complexity([planner.WORK]) == planner.complexity([planner.OTHER])
assert router.route(PART, [planner.WORK], {}, None, (), planner.needsFor(PART)) == []

# 1. A part no job fits, with the add-on's level given: it is worked out, no plan is written ahead, and what the loop
#    said is the answer, word for word.
task, state, model, asked = run()
assert ran(state) == ["work_out"] and state["ran"][0][1] == PART, state.get("ran")
assert model.planned == 0, "no plan may be written ahead for a part that is worked out"
assert all(planner.WORK not in names for names in model.offered), model.offered
assert task.recipes == [planner.WORK], task.recipes
assert "That did it, as far as the window shows." in task.answer and "Step 2: pressed Word wrap" in task.answer, task.answer
assert planning.outcome(task) is True

# 2. The window in front offers nothing for it: nothing was done or asked, and it is planned ahead after all, as such
#    a part always was; the check of a plan a model wrote itself holds for it again.
task, state, model, asked = run(text=universal.NOTHING_HERE, data={
	"nothing": True, "reached": None, "steps": [], "route": "", "broke": None, "declined": False, "asItWas": True})
assert ran(state) == ["work_out", "look"], state.get("ran")
assert model.planned >= 1 and task.recipes == [planner.OTHER], (model.planned, task.recipes)
assert universal.NOTHING_HERE not in task.answer, task.answer
work = task.steps[0]
assert work.tool == universal.TOOL and work.replaced and work.status == taskModule.SKIPPED

# 3. A question is never worked out by pressing things: it is looked up, as before.
task, state, model, asked = run(QUESTION)
assert "work_out" not in ran(state), state.get("ran")

# 4. Without a level (the tests and the evaluation scripts), with the level "off", and without the tool, a part no job
#    fits is planned ahead exactly as it was.
for options in ({"level": None}, {"level": universal.OFF}, {"withWork": False}):
	task, state, model, asked = run(**options)
	assert ran(state) == ["look"] and model.planned >= 1 and task.recipes == [planner.OTHER], (options, state.get("ran"), task.recipes)

# 5. A task that stopped before the window showed it done did not go well, and nothing is learned as a way from it; a
#    task the user said no to says nothing either way.
task, state, model, asked = run(text="Step 1: pressed View menu item. Nothing more here is clearly the way to fold the lines.",
	data={"nothing": False, "reached": False, "steps": [{}], "route": "", "broke": None, "declined": False})
assert planning.outcome(task) is False
# A no on the way, and a task whose rest was handed to the user (a question of the program's own, a field that wants
# text the request does not give), say nothing about how it went.
task, state, model, asked = run(text="Step 1: pressed View menu item. Stopped before step 2, which would have been to press Word wrap menu item, as you said.",
	data={"nothing": False, "reached": False, "steps": [{}], "route": "", "broke": None, "declined": True})
assert planning.outcome(task) is None
task, state, model, asked = run(text="Step 1: pressed Attach File button. The window in front is now Insert File. It wants something typed, into File name edit field. That is yours to type.",
	data={"nothing": False, "reached": False, "steps": [{}], "route": "", "broke": None, "declined": False, "handed": True})
assert planning.outcome(task) is None
task, state, model, asked = run(text=universal.SAID_NO, data={
	"nothing": False, "reached": None, "steps": [], "route": "", "broke": None, "declined": True})
assert planning.outcome(task) is None and task.answer.startswith("You said no"), task.answer

# 6. What worked is written on the program's scratchpad as one line by plain code; where the general way broke, what
#    brought up nothing is written down too, so that it is known the next time.
pads = Pads()
task, state, model, asked = run(pads=pads)
assert ("notepad", "To fold: press View, then press Word wrap.") in pads.learned, pads.learned
pads = Pads()
task, state, model, asked = run(pads=pads, text="Step 1: pressing View menu item brought up nothing, by its own action, the keyboard, the mouse.",
	data={"nothing": False, "reached": False, "steps": [{}], "route": "", "declined": False,
		"broke": {"thing": "View", "kind": "menu item", "ways": ["its own action", "the keyboard", "the mouse"]}})
assert pads.learned == [("notepad", "Pressing View here brought up nothing, by its own action, the keyboard, the mouse.")], pads.learned

print("test_universal_run: OK")
