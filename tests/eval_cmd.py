# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scores the sets of requests for command-line work by plain code alone: the job the planner's words point to (claw/planner.py,
claw/cmdline.py). No model, nothing runs. What this computer has does not count: no program is looked for on it.
  python tests/eval_cmd.py [held|third] [--misses]        never write a rule from the held-out set's misses"""
import json
import os
import re
import sys

import harness  # noqa: F401
from visionClaw.claw import cmdline, planner

cmdline._locate.__globals__["_seen"].clear()
cmdline._here = lambda name, locate: False


def score(name):
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", name + ".json"), encoding="utf-8") as f:
		items = json.load(f)["requests"]
	misses, reached = [], 0
	for item in items:
		got = planner.hint(item["request"])
		if (got if got in cmdline.JOBS else None) != item["cmd"]:
			misses.append((item["request"], item["cmd"], got))
		if item["cmd"] and (got == item["cmd"] or re.search(cmdline.LOOSE, item["request"].lower())):
			reached += 1
	return len(items) - len(misses), len(items), misses, reached, sum(bool(item["cmd"]) for item in items)


if __name__ == "__main__":
	which = "requests-cmd3" if "third" in sys.argv[1:] else "requests-cmd2" if "held" in sys.argv[1:] else "requests-cmd"
	right, count, missed, reached, wanted = score(which)
	print(f"{which}: {right} of {count} by plain code; the job is sure or is put to a model for {reached} of {wanted}")
	if "--misses" in sys.argv[1:]:
		for text, was, got in missed:
			print(f"  {text!r}: wanted {was}, got {got}")
