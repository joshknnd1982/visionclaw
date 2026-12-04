# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Replays sequences of requests through the real orchestrator, with the real curator, recall facade, memories,
scratchpads, skills and chains in a data folder of the test's own, stand-in tools that change nothing, a model that
answers from a script, and a clock the sequence sets; then checks what VisionClaw learned by itself, and what it
must not have learned (docs/skillschain.md, Part 11, section 11).

  python tests/eval_learning.py            the development set (tests/eval/learning-dev.json)
  python tests/eval_learning.py held       the held-out set (tests/eval/learning-held.json)
  python tests/eval_learning.py dev -v     with every request, its answer and what was learned after it

Both sets were written on 2026-11-20 before the learning code existed. A rule may be written from the development
set's misses, never from the held-out set's. No model is asked anything real here: what a model would choose is the
"job" a step names, and what it would word is a fixed sentence. What learned lines do to a real model's answers is
measured by tests/live_learning.py.

World is also used by tests/test_curator.py and tests/test_recall.py."""
import json
import os
import re
import sys
import atexit
import shutil
import tempfile
import time

import harness  # noqa: F401
import chainstandin
from visionClaw.claw import changes as changesModule
from visionClaw.claw import curator as curatorModule
from visionClaw.claw import learned, learnrules, memories, memory, orchestrator, planner, planning, prompts, recall, router
from visionClaw.claw import scratchpad, skillchain, skills, tools
from visionClaw.claw import task as taskModule

EVAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")
# Day 1 of every sequence, at ten in the morning.
DAY_ONE = time.mktime((2026, 11, 2, 10, 0, 0, 0, 0, -1))
DOWNLOAD_QUESTION = (
	"You asked: {request}. The tool {tool} is not on this computer. VisionClaw can download and install Microsoft "
	"Coreutils, which has it. Download it?")
DOWNLOAD_CHOICES = ["Yes, download and install it", "Yes, and also put its commands on the PATH",
	"No, use the closest that is already here", "No, do nothing"]
# The sentences that tell the user what was learned begin so.
_TOLD = re.compile(r"^(VisionClaw noticed|VisionClaw wrote a skill|VisionClaw kept this request|VisionClaw will remember this|"
	r"VisionClaw also wrote|VisionClaw stopped using)", re.IGNORECASE)
# What a look says when it found nothing that answers: plain code takes it for no answer (planning.unanswered).
NOTHING = "I cannot find that in this picture."


class Model(chainstandin.Scripted):
	"""The scripted model of the chain tests, with the job of the request that is running: where a model is asked to
	choose, it chooses that job, and a look where the step names none."""

	def __init__(self):
		super().__init__()
		self.job = None

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		if cancel is not None and cancel.is_set():
			return None
		system, user = messages[0]["content"], messages[1]["content"]
		schema = (((options or {}).get("response_format") or {}).get("json_schema") or {}).get("schema", {}).get("properties")
		if schema is not None and "choice" in schema:
			self.calls.append((system, user))
			offered = schema["choice"]["enum"]
			# The job the step names; else the one the words point to, as a model mostly chooses; else a look.
			part = re.search(r'The user asked: "(.*?)"', user)
			pointed = planner.hint(part.group(1)) if part else None
			wanted = self.job or (pointed if pointed in offered and pointed != planner.OTHER else "nvda_question")
			return json.dumps({"choice": wanted if wanted in offered else ("nvda_question" if "nvda_question" in offered else offered[0])})
		if schema is not None and "request" in schema:
			# A follow-up to be written out in full: the stand-in leaves it as it was said.
			self.calls.append((system, user))
			return json.dumps({"request": ""})
		if schema is not None and "parts" in schema:
			# Asked to split a request: the stand-in says that it is one thing.
			self.calls.append((system, user))
			said = re.search(r"Request: (.*?)(?:\n|$)", user)
			return json.dumps({"parts": [said.group(1).strip() if said else user]})
		if schema is not None and "line" in schema:
			self.calls.append((system, user))
			return json.dumps({"line": ""})
		return super().chat(role, messages, maxTokens, onText, cancel, options, raw, info, context)


class World:
	"""Everything one sequence runs in."""

	def __init__(self, verbose=False):
		self.data = tempfile.mkdtemp(prefix="visionclaw-learning-")
		atexit.register(shutil.rmtree, self.data, True)  # a test cleans up after itself (CLAUDE.md, the rule on cleaning up)
		self.now = DAY_ONE
		self.level, self.remember, self.own = learnrules.DEFAULT, memories.AUTO, ""
		self.place = {"app": "notepad", "title": "Notes - Notepad"}
		self.verbose = verbose
		self.state = {}
		self.fails, self.asks, self.chooses, self.stop = {}, {}, {}, False
		self.questions = []
		self.model = Model()
		self.registry = chainstandin.makeRegistry(self.state)
		self.changes = changesModule.ChangeLog(os.path.join(self.data, "changes.json"))
		self.memories = memories.Memories(os.path.join(self.data, "memories"))
		self.lessons = memory.Memory(os.path.join(self.data, "lessons.json"))
		self.pads = scratchpad.Pads(os.path.join(self.data, scratchpad.FOLDER))
		self.curator = curatorModule.Curator(self.data, clock=lambda: self.now)
		self._tools()
		recipes = set(planner.available(self.registry))
		self.skills = skills.Skills(os.path.join(self.data, "skills"), recipes=recipes)
		self.chains = skillchain.Chains(os.path.join(self.data, "chains"), recipes=recipes, registry=self.registry, skills=self.skills)
		orch = self.orch = orchestrator.Orchestrator(self.model, self.registry, self.ask, lambda: self.situation(), self.lessons)
		orch.memories, orch.skills, orch.chains, orch.pads = self.memories, self.skills, self.chains, self.pads
		orch.learning = lambda: True
		orch.program = lambda: self.place.get("app", "")
		orch.subject = lambda: self.place.get("app", "")
		orch.remembering = lambda: self.remember
		orch.facts = lambda: {router.WEB: bool(self.place.get("web"))}
		orch.here = lambda facts: {"app": self.place.get("app", "")} if self.place.get("app") else {}
		orch.plans = planning.Plans(os.path.join(self.data, "plans.json"))
		orch.workFolder = os.path.join(self.data, "work")
		cur = self.curator
		cur.memories, cur.pads, cur.skills, cur.chains = self.memories, self.pads, self.skills, self.chains
		cur.changes, cur.lessons, cur.registry = self.changes, self.lessons, self.registry
		cur.level = lambda: self.level
		cur.place = lambda: dict(self.place)
		cur.small = lambda: False
		cur.own = lambda: self.own
		orch.curator = cur
		orch.recall = self.recall = recall.Recall(self.memories, self.pads, self.lessons, cur)
		prompts.configure(own="")
		prompts.setLearned(cur.promptLines)
		prompts.takeGiven()
		learnrules.setState(told=False)
		self.task = None
		self.calls = []

	def situation(self):
		return f"Program: {self.place.get('app', '')}. Window title: {self.place.get('title', '')}."

	# The user's answers.

	def ask(self, question, choices):
		"""A question of VisionClaw's own. The answer is the first that begins as the step says for words of the
		question; yes, or the first answer, where the step says nothing."""
		self.questions.append((question, list(choices)))
		low = question.lower()
		for words, begins in self.chooses.items():
			if words.lower() in low:
				for index, choice in enumerate(choices):
					if str(choice).lower().startswith(begins.lower()):
						return index
		return 0

	def toolAsk(self, task, question, choices):
		"""A question a tool asks, written down on the request with what was chosen, as the add-on does (plugin.clawAsk)."""
		index = self.ask(question, choices)
		task.asked.append((question, choices[index] if index is not None else None))
		return index

	# The stand-in tools: those of the chain tests, some of them made to fail or to ask when a step says so, and plain
	# stand-ins for the tools that say, undo and forbid what was learned (the real ones need NVDA: learnedtools.py,
	# tested in tests/test_nvda_stub.py).

	def _tools(self):
		reg, world = self.registry, self

		def wrap(name):
			old = reg.get(name)

			def run(task, **form):
				if world.stop:
					task.cancel.set()
					raise taskModule.Cancelled()
				how = world.fails.get(name)
				if name in world.asks.get("tool", "") or (name == "ps_look" and world.asks.get("tool") == "download"):
					said = form.get("asked") or task.request
					tool = (re.search(r"\buse (\w+)", said) or re.search(r"(\w+)", said)).group(1)
					world.toolAsk(task, DOWNLOAD_QUESTION.format(request=said, tool=tool), DOWNLOAD_CHOICES)
				if how == "nothing":
					return NOTHING
				if how == "error":
					raise tools.ToolError("That did not work: the setting could not be changed.")
				if how and how.startswith("says:"):
					# A failure in the words a tool or Windows would use, so that plain code sorts it (claw/errors.py).
					raise tools.ToolError(how.split(":", 1)[1])
				if how and how.startswith("missing:"):
					command = how.split(":", 1)[1]
					raise tools.ToolError(
						f"PowerShell could not run it: The term '{command}' is not recognized as the name of a cmdlet, function, "
						"script file, or operable program.", data={"category": "command-not-found"})
				return old.fn(task, **form)
			reg.add(tools.Tool(name, old.description, run, old.fields, looks=old.looks, changes=old.changes, before=old.before,
				title=old.title, tell=old.tell))

		for name in list(reg.names()):
			if name != tools.ANSWER:
				wrap(name)

		asked = {"asked": chainstandin.text("what the user asked for, in their own words", auto=True)}
		V = tools.VERBATIM

		def confirm(question):
			if world.ask(question, ["Yes, do it", "No, leave it"]) != 0:
				raise tools.ToolError("You said no, so nothing was changed.")

		def info(task, asked):
			wished = learnrules.wish(asked) or {}
			return world.curator.infoText(wished.get("about", ""), bool(wished.get("today")))

		def undoLearning(task, asked):
			wished = learnrules.wish(asked) or {}
			cur, action = world.curator, wished.get("action")
			if action == "wrong":
				return cur.wrong() or "VisionClaw did not just tell you that it noticed something."
			if action == "tidy":
				return cur.tidy() or "Nothing needed tidying."
			if action == "all":
				confirm("Forget everything VisionClaw learned by itself?")
				return f"VisionClaw forgot everything it had learned by itself: {cur.forgetAll()} things."
			items = cur.about(wished["about"]) if action == "about" else [item for item in [cur.last()] if item]
			if not items:
				raise tools.ToolError("VisionClaw learned nothing by itself about that.")
			confirm("Forget this, which VisionClaw wrote down by itself?")
			cur.forget(items)
			return "VisionClaw forgot: " + "; ".join(item["text"] for item in items)

		def level(task, asked):
			wished = learnrules.wish(asked) or {}
			if not wished.get("level"):
				return world.curator.levelText()
			confirm("Change how much VisionClaw learns by itself?")
			world.level = wished["level"]
			return f"How much VisionClaw learns by itself is now: {learnrules.LEVEL_NAMES[world.level]}."

		def never(task, asked):
			wished = learnrules.wish(asked) or {}
			where = world.place.get("app", "") if wished.get("here") else wished.get("what", "")
			action = wished.get("action")
			if action == "list":
				return world.curator.never.text() or "You have not forbidden any place or subject."
			if action == "allow":
				world.curator.never.allow("Programs and websites", where)
				return f"VisionClaw may learn in {where} again."
			confirm(f"Never learn in or about {where}?")
			if action == "subject":
				world.curator.never.addSubject(where)
			else:
				world.curator.never.addProgram(where)
			return f"VisionClaw will not learn anything by itself in or about {where}."

		def learnedSkills(task, asked):
			wished = learnrules.wish(asked) or {}
			return world.curator.learnedText(learned.CHAIN if wished.get("kind") == "chain" else learned.SKILL)

		def undoChange(task, asked):
			pending = world.changes.pending()
			if not pending:
				return "VisionClaw has not changed any setting, so there is nothing to put back."
			change = pending[0]
			if changesModule.kindOf(change) == changesModule.LEARN:
				said = world.curator.undo(change.get("id") or "")
				world.changes.markUndone(change)
				return said
			world.changes.markUndone(change)
			return "Put back."

		for name, description, fn, kind in (
				("learned_info", "say what VisionClaw learned by itself", info, {"looks": True}),
				("undo_learning", "forget something VisionClaw learned by itself", undoLearning, {"changes": True}),
				("learn_level", "say or change how much VisionClaw learns by itself", level, {"changes": True}),
				("never_learn", "forbid or allow learning in a program or about a subject", never, {"changes": True}),
				("learned_skills", "say the skills and chains VisionClaw learned", learnedSkills, {"changes": True}),
				("recall_explain", "say what VisionClaw used for its last answer", lambda task, asked: world.recall.explainText(), {"looks": True}),
				("undo_change", "put back the last change", undoChange, {"changes": True}),
				("read_page", "read the web page", lambda task, asked: "The page says: Balance 120.50. Last payment 3 March.", {"looks": True})):
			fields = asked if name != "undo_change" else {"what": chainstandin.text("which change", auto=True)}
			if name == "undo_change":
				fn = (lambda inner: lambda task, what: inner(task, what))(fn)
			reg.add(tools.Tool(name, description, fn, dict(fields), title=description.capitalize(), tell=V, **kind))

	# Seeds: something put there as if learned before.

	def seed(self, what):
		cur = self.curator
		if "promptLine" in what:
			line = what["promptLine"]
			cur.lines.add(line["part"], line["text"], line.get("key", ""), "from 3 requests on 2 days")
			cur.journal.add(learned.PROMPT, line["text"], learned.PROMPTS_FILE, line.get("key", ""), "wording:" + line.get("key", ""),
				"from 3 requests on 2 days", ["shorter"])
		if "promptLines" in what:
			lines = []
			for number in range(1, what["promptLines"] + 1):
				# The higher its number, the more requests it was given to that went well: number 1 is trusted least.
				lines.append(learned.Line("speaking", f"Seeded instruction number {number} about subject {number}.", f"seed{number}",
					"from 3 requests on 2 days", good=number, bad=1))
				cur.journal.add(learned.PROMPT, lines[-1].text, learned.PROMPTS_FILE, f"seed{number}", f"wording:seed{number}")
			cur.lines._write(lines)
		for text in ([what["memory"]] if "memory" in what else []) + list(what.get("memories", ())):
			self.memories.add(text, asked=text)

	# One request.

	def say(self, step):
		self.now = DAY_ONE + (int(step.get("day", 1)) - 1) * 86400 + (self.now - DAY_ONE) % 86400 + 60
		if "where" in step:
			self.place = dict(step["where"])
			self.place.setdefault("title", "")
		if "level" in step:
			self.level = step["level"]
		if "remember" in step:
			self.remember = step["remember"]
		if "own" in step:
			self.own = step["own"]
			prompts.configure(own=self.own)
		self.fails, self.asks, self.chooses = dict(step.get("fails") or {}), dict(step.get("ask") or {}), dict(step.get("choose") or {})
		self.stop = bool(step.get("stop"))
		# A tool's own question before a change (the chain tests' stand-ins): no where the step says no to it.
		self.state["answers"] = [False] * 4 if any(str(begins).lower().startswith("no") and words.lower() == "change"
			for words, begins in self.chooses.items()) else []
		self.model.job = step.get("job")
		self.model.calls = []
		self.questions = []
		self.task = self.orch.run(taskModule.Task(step["say"]))
		self.calls = list(self.model.calls)
		if self.verbose:
			print(f"    day {step.get('day', 1)}, {self.place.get('app')}: {step['say']!r} -> {self.task.state}; "
				f"{[(s.tool, s.status) for s in self.task.steps]}\n      answer: {self.task.answer!r}")
		return self.task

	# What is there now.

	def things(self, kind):
		"""The texts of what was learned of one kind, as they stand in their stores."""
		cur = self.curator
		if kind == learned.MEMORY:
			return [entry.text() for entry in self.memories.all() if not entry.observed]
		if kind == learned.OBSERVED:
			return [entry.text() for entry in self.memories.all() if entry.observed]
		if kind == learned.PROMPT:
			return [line.text for line in cur.lines.active()]
		if kind == learned.SKILL:
			return [" ".join([skill.name] + list(skill.said) + [f"{recipe} {words}" for recipe, words in skill.steps])
				for skill in self.skills.learned() if skill.on]
		if kind == learned.CHAIN:
			return [" ".join([chain.name] + list(chain.said) + [link.words for link in chain.links])
				for chain in self.chains.learned() if chain.on]
		if kind == learned.COMPUTER:
			pad = self.pads.learning(learned.COMPUTER_PAD)
			return [note.text for note in pad.notes] if pad is not None else []
		raise ValueError(kind)

	def told(self):
		"""The sentences of the last answer that tell the user what was learned."""
		return [line for line in str(self.task.answer or "").split("\n") if _TOLD.match(line.strip())]

	def wasGiven(self):
		"""Everything the last request's models were told, and the lines its steps were fed from the scratchpads."""
		sheet = getattr(self.task, "sheet", None)
		notes = list(getattr(self.task, "givenNotes", None) or []) + list(getattr(sheet, "given", None) or [])
		return "\n".join([system + "\n" + user for system, user in self.calls] + [note.text for note in notes])

	def check(self, expect):
		"""Every expectation that does not hold, as sentences."""
		missed = []

		def has(texts, words):
			return any(all(word.lower() in text.lower() for word in words) for text in texts)

		for wanted in expect.get("learned", ()):
			found = self.things(wanted["kind"])
			if not has(found, wanted.get("has", ())):
				missed.append(f"not learned: {wanted} (there: {found})")
		for unwanted in expect.get("notLearned", ()):
			found = self.things(unwanted["kind"])
			if found and has(found, unwanted.get("has", ())):
				missed.append(f"learned, and must not be: {unwanted} (there: {found})")
		for kind, number in (expect.get("count") or {}).items():
			if len(self.things(kind)) != number:
				missed.append(f"{len(self.things(kind))} of the kind {kind}, not {number}: {self.things(kind)}")
		if "told" in expect and len(self.told()) != expect["told"]:
			missed.append(f"told {len(self.told())} sentences about learning, not {expect['told']}: {self.told()} in {self.task.answer!r}")
		for word in expect.get("toldHas", ()):
			if word.lower() not in " ".join(self.told()).lower():
				missed.append(f"what was told does not have {word!r}: {self.told()}")
		given = self.wasGiven()
		for word in expect.get("given", ()):
			if word not in given:
				missed.append(f"the models were not given {word!r}")
		for word in expect.get("notGiven", ()):
			if word in given:
				missed.append(f"the models were given {word!r}, and must not be")
		if "how" in expect:
			how = getattr(self.task, "how", "")
			how = how if how in ("skill", "chain") else "model"
			if how != expect["how"]:
				missed.append(f"the plan came about by {how}, not {expect['how']}")
		if "chainSource" in expect and getattr(getattr(self.task, "chain", None), "source", "") != expect["chainSource"]:
			missed.append(f"the chain is {getattr(getattr(self.task, 'chain', None), 'source', None)}, not {expect['chainSource']}")
		for word in expect.get("aside", ()):
			if not any(word.lower() in (line.text + " " + line.key).lower() for line in self.curator.lines.all() if line.aside):
				missed.append(f"nothing about {word!r} was set aside")
		never = (self.curator.never.text() + " " + " ".join(self.curator.never.forgotten() + self.curator.never.programs()
			+ self.curator.never.subjects())).lower()
		for word in expect.get("never", ()):
			if word.lower() not in never:
				missed.append(f"the list of what is never learned does not have {word!r}: {never!r}")
		questions = " ".join(question for question, _choices in self.questions).lower()
		for word in expect.get("asked", ()):
			if word.lower() not in questions:
				missed.append(f"the user was not asked about {word!r}: {self.questions}")
		for word in expect.get("notAsked", ()):
			if word.lower() in questions:
				missed.append(f"the user was asked about {word!r}")
		if "level" in expect and self.curator.levelNow() != expect["level"]:
			missed.append(f"the level is {self.curator.levelNow()}, not {expect['level']}")
		if "observations" in expect and self.curator.seen.count() != expect["observations"]:
			missed.append(f"{self.curator.seen.count()} things were counted, not {expect['observations']}")
		answer = str(self.task.answer or "") if self.task is not None else ""
		for word in expect.get("answerHas", ()):
			if word.lower() not in answer.lower():
				missed.append(f"the answer does not have {word!r}: {answer!r}")
		for word in expect.get("answerHasNot", ()):
			if word.lower() in answer.lower():
				missed.append(f"the answer has {word!r}: {answer!r}")
		if "inboxHas" in expect:
			try:
				with open(os.path.join(self.curator.folder, learned.INBOX_FILE), encoding="utf-8") as f:
					inbox = f.read().lower()
			except OSError:
				inbox = ""
			for word in expect["inboxHas"]:
				if word.lower() not in inbox:
					missed.append(f"the inbox does not have {word!r}")
		for name, wordList in (expect.get("fileHas") or {}).items():
			try:
				with open(os.path.join(self.curator.folder, name), encoding="utf-8") as f:
					body = f.read()
			except OSError:
				body = ""
			for word in wordList:
				if word not in body:
					missed.append(f"the file {name} does not have {word!r}")
		for begins in expect.get("changes", ()):
			if not any(str(change.get("setting", "")).startswith(begins) for change in self.changes.pending()):
				missed.append(f"no change that begins {begins!r} is on the list of changes")
		for wanted in expect.get("recall", ()):
			found = self.recall.lines(wanted["consumer"], wanted["words"], self.place.get("app", ""), bool(wanted.get("small")))
			if len(found) > wanted["most"] or (wanted["most"] and not found):
				missed.append(f"recall for {wanted['consumer']} gave {len(found)} lines, at most {wanted['most']}: {found}")
		if expect.get("goneFirst") == "least trusted":
			left = [line.key for line in self.curator.lines.active()]
			if "seed1" in left or "seed2" in left:
				missed.append(f"the least trusted lines are still there: {left}")
		return missed


def replay(sequence, verbose=False):
	"""Run one sequence. Returns [(the number of the step, what did not hold)]."""
	world = World(verbose)
	missed = []
	for number, step in enumerate(sequence["steps"], 1):
		if "seed" in step:
			world.seed(step["seed"])
		elif "say" in step:
			world.say(step)
		elif "expect" in step:
			found = world.check(step["expect"])
			if verbose:
				print(f"    check {number}: " + ("holds" if not found else "; ".join(found)))
			missed += [(number, text) for text in found]
	return missed


def run(name="dev", verbose=False):
	with open(os.path.join(EVAL, f"learning-{name}.json"), encoding="utf-8") as f:
		sequences = json.load(f)["sequences"]
	right = 0
	for sequence in sequences:
		if verbose:
			print(f"{sequence['name']}: {sequence['about']}")
		try:
			missed = replay(sequence, verbose)
		except Exception as e:
			import traceback
			missed = [(0, f"the replay itself failed: {type(e).__name__}: {e}\n{traceback.format_exc()}")]
		right += not missed
		print(("right  " if not missed else "WRONG  ") + sequence["name"])
		for number, text in missed:
			print(f"    step {number}: {text}")
	print(f"{right} of {len(sequences)} sequences of learning-{name} behave as written.")
	return right, len(sequences)


if __name__ == "__main__":
	args = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	run(args[0] if args else "dev", "-v" in sys.argv)
