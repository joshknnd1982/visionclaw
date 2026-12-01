# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Whether giving a step the lines of a learned layout makes a real model fill in its forms worse (claw/worksheet.py
LAYOUT_ON, which is off until this is measured).

The window is the made-up Space Trader of tests/layoutstandin.py, learned deep; a step whose own words name a thing of
it (claw/windowlearn.stepLines) is given a line about that thing after the scratchpads' lines. The requests are the
ones of tests/live_orchestrator.py that name something in that window, and eight written on 2026-11-24 before anything
was run on them, which name a control the way a person does. Everything else is as in live_orchestrator.py: the same
stand-in tools, which change nothing, so what is compared is which job the model chose and what it wrote into the form
(the "changed:" part of each result).

  VC_LAYOUT=0 python -u tests/live_layout.py MODELS auto VISIONID CODERID always > off.txt
  VC_LAYOUT=1 python -u tests/live_layout.py MODELS auto VISIONID CODERID always > on.txt
  python tests/live_layout.py --compare off.txt on.txt

Each result line is RESULT | request | state | changed; the lines of the two runs are compared request by request. Run
one live test at a time: the graphics card is shared.
"""
import os
import re
import sys

import harness
import layoutstandin
import live_orchestrator as L
from visionClaw.claw import orchestrator, partners, runtime, windowlearn, worksheet
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import CODER, VISION

# Written on 2026-11-24 before anything was run on them: each names a thing of the window by its whole name.
# The first eight (Buy, Sell, Save, Ore, Trade, Load, Save's key, Buy and Sell) named things of the made-up trading window
# that the live test's stand-in screen does not have (it has New Game, Load Game, Options and Quit), so the model clicked a
# wrong item with and without the lines and no verdict could be drawn; they were taken out on 2026-11-24 after one run, and
# these eight, which name what both windows have, were written then: so this set is not fully blind.
NEW = (
	"Click the Load Game button.",
	"Press the New Game button.",
	"Click New Game.",
	"Select the New Game button and click it.",
	"Click the Load button.",
	"Which key does the New Game button have?",
	"Click the New Game button and then the Load Game button.",
	"Start a new game by clicking New Game.",
)
NAMES = re.compile(r"\b(game|trade|help|new game|load|save|cargo|market|buy|sell|ore|water|spice|grain|silk|tools|fuel|gems|"
	r"robots|medicine|wine|maps|goods|price|stock|trend)\b", re.IGNORECASE)


def requests():
	older = [session for session in L.REQUESTS if NAMES.search(session)]
	return older + list(NEW)


def compare(offFile, onFile):
	def rows(path):
		found = {}
		for line in open(path, encoding="utf-8", errors="replace"):
			if line.startswith("RESULT | "):
				parts = line.rstrip("\n").split(" | ")
				# What the model chose and wrote into the forms, not how many layout lines the step was given.
				found[parts[1]] = parts[3:]
		return found
	off, on = rows(offFile), rows(onFile)
	same = different = 0
	for request in off:
		if request not in on:
			continue
		if off[request] == on[request]:
			same += 1
		else:
			different += 1
			print(f"DIFFERENT: {request}\n   off: {off[request]}\n   on:  {on[request]}")
	print(f"{same} requests came out the same with the layout lines, {different} differently, of {len(off)}.")


def main():
	if len(sys.argv) > 1 and sys.argv[1] == "--compare":
		return compare(sys.argv[2], sys.argv[3])
	sys.stdout.reconfigure(errors="replace")
	on = os.environ.get("VC_LAYOUT", "0") == "1"
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	reasoning = sys.argv[2] if len(sys.argv) > 2 else "auto"
	cat = L.OneModelCatalog(folder, harness.visionMateData())
	chosen = {"backend": "auto", "visionModel": sys.argv[3] if len(sys.argv) > 3 else "",
		"coderModel": sys.argv[4] if len(sys.argv) > 4 else ""}
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	partners.setInstalled([partners.JAWS, partners.CLASSIC])
	print("vision:", rt.entry(VISION)["name"], "| coder:", rt.entry(CODER)["name"], "| layout lines given to steps:", on, flush=True)
	worksheet.LAYOUT_ON = on
	given = []

	def layoutLines(query):
		lines = windowlearn.stepLines(layoutstandin.spaceTrader(), query)
		if lines:
			given.append((query, lines))
		return lines

	def askUser(question, choices):
		print("   ASKED:", question, choices)
		return 0

	try:
		for request in requests():
			state = {}
			before = len(given)
			orch = orchestrator.Orchestrator(rt, L.makeRegistry(rt, state), askUser, lambda: "Program: spacetrader. Window title: Space Trader - "
				"Main Menu. Focused control: button, New Game.", L.Memory("nul"))
			orch.layoutLines = layoutLines
			L.runOne(orch, request, reasoning, state, False)
			sys.stdout.flush()
			print(f"RESULT | {request} | {len(given) - before} layout lines | {sorted(state.items(), key=str)}", flush=True)
	finally:
		rt.stop()
	print(f"\nSteps that were given layout lines: {len(given)}.")
	for query, lines in given[:12]:
		print("  ", query[:70], "->", lines[0][:150])


if __name__ == "__main__":
	main()
