# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scores, by plain code alone, whether a request is taken as code to be written (goose_task), as talk, or as neither, in the Ask window
and in the chat (claw/talk.py, claw/goose.py, claw/chatdo.py). A question about the world ("look") must at least be one the talking
model answers where nothing on this computer does. No model, nothing runs.
  python tests/eval_intent.py [held|third] [--misses]        never write a rule from the held-out set's misses"""
import json
import os
import sys

import harness  # noqa: F401
from eval_chatdo import registry  # noqa: E402
from visionClaw.claw import chatdo, cmdline, goose, planner, talk

cmdline._here = lambda name, locate: False


def score(name):
	goose.setState(True, goose.ASK_ME, ["Garden"])
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", name + ".json"), encoding="utf-8") as f:
		items = json.load(f)["requests"]
	misses, chatMisses, tools = [], [], registry()
	for item in items:
		text, want = item["request"], item["want"]
		got = planner.hint(text)
		right = {"code": got == goose.TASK, "talk": got == talk.JOB, "look": got in (talk.JOB, planner.OTHER, "nvda_question", "explain_keys") and talk.may(text),
			None: got not in (goose.TASK, talk.JOB) and not (got in ("nvda_question", "explain_keys") and talk.may(text))}[want]
		if not right:
			misses.append((text, want, got))
		way = chatdo.act(text, tools)
		if not {"code": way.kind == chatdo.DO and way.recipe == goose.TASK, "talk": way.kind == chatdo.TALK, "look": way.kind == chatdo.TALK, None: way.kind != chatdo.TALK}[want]:
			chatMisses.append((text, want, way))
	goose.setState(False)
	return items, misses, chatMisses


if __name__ == "__main__":
	which = "requests-intent3" if "third" in sys.argv[1:] else "requests-intent2" if "held" in sys.argv[1:] else "requests-intent"
	items, misses, chatMisses = score(which)
	print(f"{which}: {len(items) - len(misses)} of {len(items)} in the Ask window, {len(items) - len(chatMisses)} of {len(items)} in the chat")
	if "--misses" in sys.argv[1:]:
		for text, was, got in misses:
			print(f"  Ask {text!r}: wanted {was}, got {got}")
		for text, was, got in chatMisses:
			print(f"  chat {text!r}: wanted {was}, got {got}")
