# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scores the two sets for the last-resort native helpers by plain code alone (docs/skillschain.md, Part 10):
which helper job the user's own words reach (claw/lastresort.wish), or none, and whether the last-resort gate opens
for each case of "gate". No model, nothing is run, nothing is looked at.

  python tests/eval_native.py [held] [--misses]

Without "held" the development set (tests/eval/requests-native.json); with it the held-out one
(requests-native2.json): never write a rule from its misses.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import harness  # noqa: E402,F401
from visionClaw.claw import lastresort  # noqa: E402


def score(name):
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
		data = json.load(f)
	right, misses = 0, []
	for item in data["requests"]:
		got = lastresort.jobOf(item["request"])
		if got == item["native"]:
			right += 1
		else:
			misses.append(f"{item['request']!r}: wanted {item['native']}, got {got}")
	gates, gateMisses = 0, []
	for case in data.get("gate", ()):
		opened, why = lastresort.gate(case["words"], lastresort.Tried(case["tried"]))
		if opened == case["open"]:
			gates += 1
		else:
			gateMisses.append(f"{case['case']}: wanted {'open' if case['open'] else 'closed'}, got {'open' if opened else 'closed'} ({why})")
	return right, len(data["requests"]), misses, gates, len(data.get("gate", ())), gateMisses


def main():
	held = "held" in sys.argv[1:]
	name = "requests-native2" if held else "requests-native"
	right, total, misses, gates, cases, gateMisses = score(name)
	print(f"{name}: the helper job, or none, read rightly for {right} of {total} requests; the gate right in {gates} of {cases} cases.")
	if "--misses" in sys.argv[1:] and not held:
		for miss in misses + gateMisses:
			print("  " + miss)
	elif misses or gateMisses:
		print(f"  {len(misses) + len(gateMisses)} misses" + (" (not listed for the held-out set)." if held else "; add --misses to list them."))


if __name__ == "__main__":
	main()
