# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Everyday edit words read as keys by plain code (claw/shapes.py, keysSaid and editKeysSaid; the key from the notes on
Windows' own keys), on the two sets written on 2026-12-08 before the code: tests/eval/editkeys.json (to write rules from)
and editkeys-held.json (held out). No model is asked.

python tests/eval_editkeys.py [held] [--misses]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import shapes

EVAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")


def score(name):
	"""(right, wrong rows, how many) for one set."""
	data = json.load(open(os.path.join(EVAL, name + ".json"), encoding="utf-8"))["requests"]
	wrong = []
	for item in data:
		got = shapes.said("press_keys", "keys", item["request"], [], 0)
		if got != item["keys"]:
			wrong.append((item["request"], item["keys"], got))
	return len(data) - len(wrong), wrong, len(data)


def main():
	name = "editkeys-held" if "held" in sys.argv[1:] else "editkeys"
	right, wrong, total = score(name)
	print(f"{name}: {right} of {total} right")
	if "--misses" in sys.argv[1:] or name == "editkeys":
		for request, expected, got in wrong:
			print(f"  {request!r}: expected {expected}, got {got}")


if __name__ == "__main__":
	main()
