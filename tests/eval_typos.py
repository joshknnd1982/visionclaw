# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Words typed in a hurry or written down wrongly by a speech model, read by plain code: are they understood as what
was meant, and does the planner's first pattern name the same job? (claw/spelling.py, Grammar.read.)

The four sets in tests/eval were written on 2026-11-25 before any of the code existed: typos.json and misheard.json to
write from, typos-held.json and misheard-held.json held out. For each request: whether the reading of what was said is
the reading of what was meant (text), and whether the planner's first pattern names the same job for both (job), with
the correction and without it. A request whose said and meant are the same must not be changed at all (kept).

  python tests/eval_typos.py [typos|typos-held|misheard|misheard-held|all] [--misses] [--windows]

--windows also asks Windows' own spell checker on this computer which words are real (winspell.py), as VisionClaw does
inside NVDA. --misses lists what was not read rightly; never use it on a held-out set to write a rule from.
"""
import json
import os
import re
import sys

import harness  # noqa: F401
from visionClaw.claw import planner, understand

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")
SETS = ("typos", "misheard", "typos-held", "misheard-held")


def plain(text):
	return re.sub(r"[^a-z0-9' ]+", " ", str(text or "").lower().replace("’", "'")).split()


def score(name, grammar, misses=False):
	items = json.load(open(os.path.join(HERE, name + ".json"), encoding="utf-8"))["pairs"]
	bare = understand.Grammar(None)
	bare.spelling = False
	counts = {"text": 0, "job": 0, "jobBefore": 0, "kept": 0, "changes": 0, "same": 0, "typos": 0, "doubts": 0}
	for item in items:
		said, meant = item["said"], item["meant"]
		reading = grammar.read(said)
		goal = grammar.read(meant)
		same = said == meant
		if same:
			counts["same"] += 1
			kept = plain(reading.text) == plain(bare.read(said).text)
			counts["kept"] += kept
			if misses and not kept:
				print(f"  changed: {said!r} -> {reading.text!r}")
			continue
		counts["typos"] += 1
		right = plain(reading.text) == plain(goal.text)
		counts["text"] += right
		job, wanted = planner.hint(reading.text), planner.hint(goal.text)
		counts["job"] += job == wanted
		counts["jobBefore"] += planner.hint(bare.read(said).text) == wanted
		counts["doubts"] += bool(reading.doubts)
		if misses and not right:
			print(f"  {said!r} -> {reading.text!r}, meant {goal.text!r}" + (f"; doubts {reading.doubts}" if reading.doubts else ""))
	print(f"{name}: read as meant {counts['text']} of {counts['typos']}; job as meant {counts['job']} of {counts['typos']} "
		f"(without the correction {counts['jobBefore']}); left alone {counts['kept']} of {counts['same']}; "
		f"with a doubt for a model {counts['doubts']}")
	return counts


def main():
	args = [a for a in sys.argv[1:] if not a.startswith("--")]
	names = SETS if not args or args[0] == "all" else (args[0],)
	grammar = understand.Grammar(None)
	if "--windows" in sys.argv:
		sys.path.insert(0, harness.PLUGIN_DIR)
		import winspell
		grammar.oracle = winspell.Speller().realWords
	for name in names:
		score(name, grammar, "--misses" in sys.argv and not name.endswith("held"))


if __name__ == "__main__":
	main()
