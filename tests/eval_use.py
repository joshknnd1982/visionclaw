# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scores, by plain code alone, what the words of the Phase 8 evaluation sets reach (docs/skillschain.md, Part 08):
for a request that names an ability, whether the planner's first pattern gives the job and plain code the ability the
set names; for a request that must stay with an older job, that no PowerShell job takes it; for a request that must
start a chain file, that it starts that one and no other. No model, nothing is run. The real model's choice is
measured with tests/eval_routing.py (VC_SET=requests-use) and tests/live_powershell.py choose.

  python tests/eval_use.py            the development set, tests/eval/requests-use.json
  python tests/eval_use.py held       the held-out set, requests-use2.json: never write a rule from its misses
  python tests/eval_use.py --misses   also say each miss (for the development set only)
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import planner, psabilities, skillchain

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
	held = "held" in sys.argv[1:]
	name = "requests-use2" if held else "requests-use"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as f:
		items = json.load(f)["requests"]
	chains = skillchain.Chains("")
	right = {"ability": [0, 0], "older": [0, 0], "chain": [0, 0], "no chain": [0, 0]}
	misses = []
	for item in items:
		request = item["request"]
		wish = psabilities.wish(request)
		job = planner.hint(request)
		if "chain" in item:
			found = chains.choose(request)[0] if chains is not None else None
			slug = found.slug if found is not None else False
			kind = "chain" if item["chain"] else "no chain"
			good = slug == item["chain"] if item["chain"] else slug is False and job in item["expect"][0]
			got = f"chain {slug}, job {job}"
		elif item["ability"]:
			kind = "ability"
			good = bool(wish) and wish.get("ability") == item["ability"] and job in item["expect"][0]
			got = f"job {job}, ability {wish.get('ability') if wish else None}"
		else:
			kind = "older"
			good = job not in psabilities.JOBS or job in item["expect"][0]
			got = f"job {job}"
		right[kind][0] += good
		right[kind][1] += 1
		if not good:
			misses.append(f"{request!r}: wanted {item.get('ability') or item.get('chain') or item.get('expect')}, got {got}")
	total = sum(count for _good, count in right.values())
	print(f"{name}: {sum(good for good, _count in right.values())} of {total} by plain code. " + "; ".join(
		f"{kind}: {good} of {count}" for kind, (good, count) in right.items() if count))
	if misses and ("--misses" in sys.argv[1:]) and not held:
		print("\n".join("  " + miss for miss in misses))
	elif misses and held:
		print(f"  {len(misses)} misses; they are not listed, because this set is held out.")


if __name__ == "__main__":
	main()
