# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scores the two sets of requests about Goose by plain code alone (docs/PLAN-goose.md, B2): which job the user's own words
reach (claw/goose.wish), or none. No model, nothing is started.

  python tests/eval_goose.py [run] [held] [--misses]   (run: running a finished program of a project)

Without "held" the set to write from (tests/eval/requests-goose.json); with it the held-out one (requests-goose2.json):
never write a rule from its misses.
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import goose


def score(name):
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", name + ".json"), encoding="utf-8") as f:
		whole = json.load(f)
	items = whole["requests"]
	goose.setState(bool(whole.get("projects")), projects=whole.get("projects") or ())
	misses = [(item["request"], item["goose"], goose.jobOf(item["request"])) for item in items if goose.jobOf(item["request"]) != item["goose"]]
	goose.setState(False)
	return len(items) - len(misses), len(items), misses


if __name__ == "__main__":
	which = "requests-goose" + ("-run" if "run" in sys.argv[1:] else "") + ("2" if "held" in sys.argv[1:] else "")
	right, count, missed = score(which)
	print(f"{which}: {right} of {count}")
	if "--misses" in sys.argv[1:]:
		for text, wanted, got in missed:
			print(f"  {text!r}: wanted {wanted}, got {got}")
