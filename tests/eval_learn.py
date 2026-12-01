# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The two sets for learning a window quick or deep, scored by plain code alone: no model, nothing carried out.

For each request of tests/eval/requests-learn.json (to write rules from) or requests-learn2.json (held out), two things:
- the job: whether the planner's first pattern names a job the request expects (planner.hint after the words are
  understood, claw/understand.py), with what must be so for the words set first (state: told, touring);
- what the words ask: for a request that expects learn_layout, whether claw/windowlearn.wish reads the wanted do, and
  the mode where the set names one.
The job learn_layout is decided by plain code (planner._SURE), so for its requests this is what a real model would be
given too; the requests that must go elsewhere are scored with the real model by tests/eval_routing.py.

  python tests/eval_learn.py            the development set, with its misses
  python tests/eval_learn.py held       the held-out set: numbers only, never its misses, unless --misses is given
  python tests/eval_learn.py 3          the third set (requests-learn3.json, written in the owner's own style after his
                                        first request inside NVDA), held out the same way; 4 the fourth (requests-learn4.json)
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import planner, understand
from visionClaw.claw import windowlearn as W

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval")


def score(name):
	"""(jobs right, words right of those that expect learn_layout, how many expect it, all, the misses)."""
	items = json.load(open(os.path.join(HERE, name), encoding="utf-8"))["requests"]
	grammar = understand.Grammar(None)
	jobs = words = ours = 0
	misses = []
	for item in items:
		W.setState(told=item.get("state") == "told", touring=item.get("state") == "touring")
		said = grammar.read(item["request"]).text
		job = planner.hint(said)
		fine = job in item["expect"][0]
		jobs += fine
		wordsFine = True
		if W.JOB in item["expect"][0]:
			ours += 1
			got, want = W.wish(said), item["wish"]
			dos = want["do"] if isinstance(want["do"], list) else [want["do"]]
			wordsFine = got is not None and got["do"] in dos and (not want.get("mode") or got["mode"] == want["mode"])
			words += wordsFine
		if not (fine and wordsFine):
			misses.append((item["request"], item.get("state") or "", job, (W.wish(said) or {}).get("do")))
	W.setState(False, False)
	return jobs, words, ours, len(items), misses


if __name__ == "__main__":
	numbered = next((arg for arg in sys.argv[1:] if arg in ("3", "4")), "")
	held = "held" in sys.argv[1:] or bool(numbered)
	name = f"requests-learn{numbered}.json" if numbered else "requests-learn2.json" if held else "requests-learn.json"
	jobs, words, ours, total, misses = score(name)
	print(f"{name}: the job right for {jobs} of {total}; what the words ask right for {words} of {ours} that expect {W.JOB}.")
	if not held or "--misses" in sys.argv[1:]:
		for request, state, job, do in misses:
			print(f"  MISS {request!r}{' (' + state + ')' if state else ''}: job {job}, do {do}")
	elif misses:
		print(f"  {len(misses)} misses; they are not shown for the held-out set: write no rule from them.")
