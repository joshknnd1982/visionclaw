# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scores the sets of requests to take a program apart by plain code alone (claw/takeapart.wish). No model, nothing runs.
  python tests/eval_apart.py [held] [--misses]        never write a rule from the held-out set's misses"""
import json
import os
import re
import sys

import harness  # noqa: F401
from visionClaw.claw import takeapart


def score(name):
	with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", name + ".json"), encoding="utf-8") as f:
		items = json.load(f)["requests"]
	misses, offered = [], 0
	for item in items:
		got = takeapart.wish(item["request"])
		if (got["job"] if got else None) != item["apart"]:
			misses.append((item["request"], item["apart"], got and got["job"]))
		if item["apart"] and (got or re.search(takeapart.LOOSE, item["request"].lower())):
			offered += 1
	return len(items) - len(misses), len(items), misses, offered, sum(bool(item["apart"]) for item in items)


if __name__ == "__main__":
	which = "requests-apart2" if "held" in sys.argv[1:] else "requests-apart"
	right, count, missed, offered, wanted = score(which)
	print(f"{which}: {right} of {count} by plain code; the job reaches a model or is sure for {offered} of {wanted}")
	if "--misses" in sys.argv[1:]:
		for text, was, got in missed:
			print(f"  {text!r}: wanted {was}, got {got}")
