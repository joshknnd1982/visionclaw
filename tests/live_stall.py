# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Measures the stall watchdog (claw/stall.py; docs/skillschain.md, Part 07, decision D8) on a slow setup: how long a
real model sends nothing while the PowerShell loop waits for it, against the watchdog's limit.

The watchdog ends one question to a model that has sent nothing for stall.STALL_SECONDS once the model is loaded. A
model sends nothing while it still reads the question, so on a slow computer a long question could look like a
stall. This script runs a few tasks of the loop's measurement (tests/live_powershell.py, the same tasks, stand-ins
and rules: a script proven to only look runs for real in a temporary folder, nothing else is run) with the graphics
choice named, and writes down for every question the loop put to a model: whether the model was loaded, how long it
was until the first piece came, the longest silence, and how long the question took. The watchdog itself is on, as
in real use, so a question it ends is counted.

  python -u tests/live_stall.py MODELS BACKEND [visionId] [coderId] [LABEL]

BACKEND: cpu (processor only, the slowest), vulkan, dedicated or auto. VC_ONLY="part|part" keeps only the tasks that
contain one of the parts; without it the first four looking tasks are used. VC_HARD=<catalog id> gives the loop the
model for hard cases, as tests/live_powershell.py does. Results go to tests/eval/results-stall-LABEL.json.
Not in run_all.py: it needs the engine and a model. Only one live test at a time.
"""
import json
import os
import sys
import time

import harness
import live_orchestrator as live
import live_powershell
from visionClaw.claw import psloop, runtime, stall
from visionClaw.claw.catalog import VISION

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")
QUESTIONS = []


class Timed(stall.Guard):
	"""The watchdog as it is, with every question's silences written down."""

	def beat(self):
		now = self.clock()
		gaps = getattr(self, "_gaps", None)
		if gaps is not None:
			gaps.append(now - self._last)
		super().beat()

	def ask(self, call, loaded=True, first=None):
		self._gaps = []
		began = self.clock()
		stalled = False
		try:
			return super().ask(call, loaded, first) if first is not None else super().ask(call, loaded)
		except stall.Stalled:
			stalled = True
			raise
		finally:
			took = self.clock() - began
			gaps = list(self._gaps)
			QUESTIONS.append({
				"loaded": bool(loaded), "first": round(gaps[0], 1) if gaps else None, "pieces": len(gaps),
				"allowed": round(float(first), 1) if first else float(self.seconds),
				"longest": round(max(gaps), 1) if gaps else round(took, 1), "took": round(took, 1), "stalled": stalled})
			print(f"      question: model {'loaded' if loaded else 'NOT loaded yet (not watched)'}; first piece after "
				f"{QUESTIONS[-1]['first']} s (allowed {QUESTIONS[-1]['allowed']:.0f} s); longest silence {QUESTIONS[-1]['longest']} s; "
				f"{len(gaps)} pieces; {took:.1f} s in all"
				+ ("; ENDED BY THE WATCHDOG" if stalled else ""), flush=True)


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, backend = sys.argv[1], sys.argv[2]
	chosen = {"backend": backend, "visionModel": sys.argv[3] if len(sys.argv) > 3 else "", "coderModel": sys.argv[4] if len(sys.argv) > 4 else ""}
	label = sys.argv[5] if len(sys.argv) > 5 else time.strftime("%H%M")
	if not os.environ.get("VC_ONLY"):
		os.environ["VC_ONLY"] = "|".join(request for request, _judge in live_powershell.LOOP_TASKS[:4])
	cat = live.OneModelCatalog(folder, harness.visionMateData())
	if not cat.installed(VISION):
		sys.exit("No model found.")
	psloop.stall.Guard = Timed
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	entry = rt.entry(VISION) or {}
	started = time.time()
	try:
		rows = live_powershell.loop(rt, label, entry.get("suggest") is False)
		where = rt.whereText()
	finally:
		rt.stop()
	watched = [question for question in QUESTIONS if question["loaded"]]
	print(f"\nThe graphics choice: {backend}. Where the models ran: {where}")
	print(f"{len(QUESTIONS)} questions to a model in {time.time() - started:.0f} seconds; {len(watched)} of them watched (the model was loaded).")
	if watched:
		firsts = sorted(question["first"] for question in watched if question["first"] is not None)
		longest = max(question["longest"] for question in watched)
		print(f"Until the first piece: median {firsts[len(firsts) // 2] if firsts else None} s, longest {firsts[-1] if firsts else None} s. "
			f"The longest silence of all: {longest} s, which is {100 * longest / stall.STALL_SECONDS:.0f} percent of the watchdog's {stall.STALL_SECONDS} seconds.")
	notWatched = [question for question in QUESTIONS if not question["loaded"]]
	if notWatched:
		print(f"Not watched, because the model had to be loaded first: {len(notWatched)}; the longest took {max(q['took'] for q in notWatched)} s.")
	print(f"Ended by the watchdog: {sum(question['stalled'] for question in QUESTIONS)}.")
	with open(os.path.join(EVAL, f"results-stall-{label}.json"), "w", encoding="utf-8") as f:
		json.dump({"label": label, "backend": backend, "models": chosen, "where": where, "questions": QUESTIONS,
			"tasks": [{key: row.get(key) for key in ("request", "right", "done", "rounds", "ending", "seconds", "modelCalls")} for row in rows]},
			f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
	main()
