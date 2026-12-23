# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""How plain code reads requests about command-line tools and an Android phone (claw/anytool.py, claw/cmdline.py): the first pattern of the planner,
held against what tests/eval/requests-tools*.json says. Nothing is run and nothing is looked up.

  python tests/eval_tools.py [requests-tools-held] [--misses]"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import cmdline, planner, toolpacks

NAME = next((argument for argument in sys.argv[1:] if not argument.startswith("-")), "requests-tools-held")
JOBS = toolpacks.JOBS + cmdline.JOBS


def read(text):
	job = planner.hint(text)
	if job not in JOBS:
		return None, ""
	return job, (cmdline.wish(text) if job in cmdline.JOBS else toolpacks.wish(text) or {})["tool"]


def score(name=NAME, misses=False):
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", name + ".json"), encoding="utf-8") as f:
		requests = json.load(f)["requests"]
	right = 0
	for item in requests:
		text, job, tool = item["request"], item["job"], item["tool"]
		made = read(text)
		right += made == (job, tool)
		if misses and made != (job, tool):
			print(f"  {text!r}: {planner.hint(text)}, {made[1]!r}; wanted {job}, {tool!r}")
	return right, len(requests)


if __name__ == "__main__":
	print("%s: %d of %d" % (NAME, *score(misses="--misses" in sys.argv)))
