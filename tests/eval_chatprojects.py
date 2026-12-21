# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of the words about projects (Group 8c, idea 20 of docs/PLAN-chatbot.md, chatprojects.wish), on a set
written before the code: tests/eval/chat-project.json (to write from) or chat-project-held.json (held out). No model runs.

	python tests/eval_chatprojects.py [chat-project-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatprojects

HERE = os.path.dirname(os.path.abspath(__file__))


def _same(first, second):
	return " ".join(first.split()).casefold() == " ".join(second.split()).casefold()


def right(case):
	"""(whether plain code reads a case as it is written, what it read)."""
	got = chatprojects.wish(case["message"], case.get("names", ()), case.get("open", ""))
	wanted = case["expect"]
	if wanted is None or got is None:
		return got is wanted, got
	return got.kind == wanted["kind"] and ("name" not in wanted or _same(got.name, wanted["name"])) and (
		"what" not in wanted or _same(got.what, wanted["what"])), got


def misses(name):
	"""The cases of a set plain code reads otherwise than they are written, for tests/test_chatprojects.py."""
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		return [(case["message"], got) for case in json.load(handle)["items"] for ok, got in [right(case)] if not ok]


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	name = names[0] if names else "chat-project"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	count = 0
	for case in cases:
		ok, got = right(case)
		count += ok
		if not ok or "-v" in sys.argv:
			print(("ok   " if ok else "MISS ") + f"{case['message']!r}: {got}; wanted {case['expect']}")
	print(f"{name}: {count} of {len(cases)} right")
	return 0 if count == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
