# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""A step that one of VisionClaw's own rules refuses is the same on every try (claw/errors.py, the category
"refused"): the user is not asked to skip it, try it again or stop, and the answer says why. Found inside NVDA on
2026-11-24: "use the native helper on this window", said in NVDA's own Settings window, was refused, the user was
asked "Skip this step and go on, Try this step again, Stop the task", and the answer said only "This could not be
done". A step that failed for another reason is still asked about, as before.

Whole requests go through the orchestrator with a scripted model and stand-in tools.

  python tests/test_refused.py
"""
import json
import os
import shutil
import tempfile

import harness  # noqa: F401
from visionClaw.claw import orchestrator, tools
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION

DATA = tempfile.mkdtemp(prefix="visionclaw-refused-")
GOOD = {"setting": "speech.rate", "value": "70"}
RULE = "VisionClaw never changes this setting by one of its own rules. Change it in NVDA's settings yourself."


class FakeRuntime:
	def hasModel(self, role):
		return True

	def entry(self, role):
		return {"thinking": False, "id": "qwen-stand-in-9b" if role == VISION else "coder-stand-in-1.5b"}

	def chat(self, role, messages, maxTokens, onText=None, cancel=None, options=None, raw=False, info=None, context=None):
		if cancel is not None and cancel.is_set():
			return None
		system = messages[0]["content"]
		if system.startswith("You choose how VisionClaw"):
			return json.dumps({"choice": "change_setting"})
		if system.startswith("You are VisionClaw, an assistant inside the NVDA screen reader, helping"):
			return json.dumps(GOOD)
		if system.startswith("Another model is stuck"):
			return json.dumps({"hint": "Use the id speech.rate exactly."})
		raise AssertionError("unexpected prompt: " + system[:60])


def run(problem, choices=()):
	"""A request whose second step fails with problem; returns (the task, the questions the user was asked)."""
	asked, choices = [], list(choices)

	def askUser(question, options):
		asked.append((question, options))
		return choices.pop(0) if choices else None

	def refuse(task, setting, value):
		raise tools.ToolError(problem)
	reg = tools.Registry()
	reg.add(tools.Tool("find_setting", "find an NVDA setting by words",
		lambda task, words: "speech.rate: speech: rate. Now: 50. Allowed: a number from 0 to 100.",
		{"words": {"type": "string", "description": "keywords", "auto": True}}, looks=True, title="Finding the setting"))
	reg.add(tools.Tool("set_setting", "change an NVDA setting", refuse, {
		"setting": {"type": "string", "description": "the id from find_setting"},
		"value": {"type": "string", "description": "the new value"}}, changes=True, before="find_setting", title="Changing the setting"))
	reg.add(tools.Tool(tools.ANSWER, "tell the user the result", lambda task: ""))
	orch = orchestrator.Orchestrator(FakeRuntime(), reg, askUser, lambda: "Program: notepad.")
	orch.workFolder = os.path.join(DATA, "work")
	orch.program = lambda: "notepad"
	orch.facts = lambda: {"web": False}
	task = taskModule.Task("Please set the speech rate to 70 percent")
	orch.run(task)
	return task, asked


def main():
	# Refused by a rule: nothing asked, the answer says why, and the request ends as done.
	task, asked = run(RULE)
	assert not any("What should VisionClaw do?" in question for question, _options in asked), asked
	assert task.state == taskModule.DONE, task.state
	# Said once: on the code before 2026-11-25, "This could not be done: ..." followed the rule's own sentence, which says
	# the same (found inside NVDA: "Nothing was typed: ... This could not be done: type hello.").
	assert RULE in task.answer and "This could not be done" not in task.answer, task.answer
	# Another failure is still put to the user, who chooses what happens.
	task, asked = run("The setting could not be written, because the file is in use.", choices=[orchestrator.SKIP])
	assert any("What should VisionClaw do?" in question for question, _options in asked), asked
	print("  a step refused by one of VisionClaw's own rules: not asked about again, and the answer says why")
	print("OK")


if __name__ == "__main__":
	try:
		main()
	finally:
		shutil.rmtree(DATA, ignore_errors=True)
