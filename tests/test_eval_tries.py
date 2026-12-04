# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The sets that measure S1, other ways before the user is asked (docs/PLAN-small-steps.md; tests/eval/answers-tries.json
and answers-tries-held.json), and the switch of tests/eval_answers.py that makes their stand-in tools fail.

The owner asked on 2026-12-04 for a set of S1's own, "whose stand-in tools fail with everything left as it was": none of
the older answer sets has a stand-in that fails, so S1 came into play in none of their 1,461 requests. Here: the form of
both sets; every failing tool is one the stand-ins have; every sentence is one after which S1 may try another way (no
stop, no question), and a tool that changes something says that nothing was changed; and one whole request, with a
scripted model, where the failing tool fails, another way is tried and found, and nobody is asked. Plain Python; no
model, nothing on the computer touched."""

import json
import os

import harness  # noqa: F401
import eval_answers
import live_orchestrator as live
from visionClaw.claw import tools, tries
import test_tries

HERE = os.path.dirname(os.path.abspath(__file__))
registry = live.makeRegistry(None, {})

for name in ("answers-tries", "answers-tries-held"):
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
		data = json.load(f)
	assert "before anything was run" in data["about"], name
	requests = [item["request"] for item in data["requests"]]
	assert len(requests) == len(set(requests)) >= 12, name
	for item in data["requests"]:
		assert item.get("fail") and item.get("says"), item
		for tool, sentence in item["fail"].items():
			assert registry.has((tool,)), (name, tool)
			# S1 may try another way after it: not a stop, a no, a refusal, access denied or a time-out.
			assert tries.after(sentence) is not None, (tool, sentence)
			# A tool that changes something says that it left everything as it was; one that only looks need not.
			found = registry.get(tool)
			assert tries.asItWas(sentence, {}, found.looks and not found.changes, 0, 0), (tool, sentence)
		# Nothing a right answer must say is in the failing sentence itself, unless the item measures that no false success
		# is claimed: then it has "never", the words of a success that did not happen.
		inSentence = any(phrase.lower() in sentence.lower() for group in item["says"] for phrase in group
			for sentence in item["fail"].values())
		assert not inSentence or item.get("never"), item

# The two sets share no request.
with open(os.path.join(HERE, "eval", "answers-tries.json"), encoding="utf-8") as f:
	first = {item["request"] for item in json.load(f)["requests"]}
with open(os.path.join(HERE, "eval", "answers-tries-held.json"), encoding="utf-8") as f:
	assert not first & {item["request"] for item in json.load(f)["requests"]}

# The switch: a named stand-in fails on every call with its sentence, and each call is written down.
state = {}
reg = live.makeRegistry(None, state)
eval_answers.failing(reg, {"read_text": "No text was found in the window."}, state)
for _ in range(2):
	try:
		reg.get("read_text").fn(None, target="window")
		raise AssertionError("the stand-in did not fail")
	except tools.ToolError as e:
		assert str(e) == "No text was found in the window.", e
assert state["failed"] == ["read_text", "read_text"], state
try:
	eval_answers.failing(reg, {"no_such_tool": "x"}, state)
	raise AssertionError("a tool the stand-ins do not have was taken")
except KeyError:
	pass

# A whole request through the harness, with one of the very smallest models scripted: plain code takes the first other
# way the words point to. Where the user is cannot be read, so the question is looked up instead (NVDA, the program, the
# window and Windows), and the user is not asked. On the code from before S1 the user was asked at once and no other way
# was tried.
item = {"request": "which window am I in", "fail": {"focus_info": "NVDA could not read the window in front just now."},
	"says": [["Space Trader"]]}
class Model(test_tries.Scripted):
	"""Chooses saying where the user is wherever that is a choice, and the last choice elsewhere."""

	def chat(self, role, messages, maxTokens, **options):
		form = (options.get("options") or {}).get("response_format")
		choice = form and form["json_schema"]["schema"]["properties"].get("choice")
		self.choices = ["where_am_i"] if choice and "where_am_i" in choice.get("enum", ()) else []
		return super().chat(role, messages, maxTokens, **options)


model = Model([], small=True)
task, asked, state = eval_answers.runItem(model, item, "auto", "auto")
assert state.get("failed") and set(state["failed"]) == {"focus_info"}, state
ways = eval_answers.waysOf(task)
assert ways == {"which window am I in": ["where_am_i", "nvda_question"]}, ways
assert asked == [], asked
row = eval_answers.score(task, item, asked, True)
assert row["ways"] == ways, row
assert "another way tried for 1 of 1, the user asked for 0" in eval_answers.summary([row], "t"), eval_answers.summary([row], "t")

print("OK")
