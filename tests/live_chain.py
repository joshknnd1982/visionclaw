# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The real model runs VisionClaw's chains of skills from the request to the answer (docs/skillschain.md, Part 06),
against the live test's stand-in tools and stand-in PowerShell: nothing on the computer is changed, no script is made
and nothing is run. For each chain: whether it was the chain wanted, how many of its links were done, how long it
took, how often the user was asked, and the answer, which is printed whole: read every one.

  python -u tests/live_chain.py MODELS [visionId] [coderId] [stepwise] [label]

The ten chains VisionClaw comes with, each started by words of the development set (tests/eval/requests-chain.json),
then the three requests the owner named: a long request of several things, a PowerShell task with a tool missing,
and a settings change that is read back. The user's answer to every question is the first choice (go ahead, yes).
Results go to tests/eval/results-chains-<label>.json. Only one live test at a time: the graphics card is shared.
"""
import json
import os
import sys
import time

import harness
import live_orchestrator as live
from visionClaw.claw import orchestrator, partners, router, runtime, skillchain
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")
NOTEPAD = "Program: notepad. Window title: notes.txt - Notepad. Focused control: edit, Text editor."

# (the request, the chain's folder name or True for a chain compiled from the request, what the answer must say: groups
# of words of which it must have one each, from the facts of the stand-in tools)
RUNS = (
	("search my documents for the word dentist and read me the lines around it", "find-and-read", [["plan.txt"], ["budget"]]),
	("find out why nvda did that", "why-did-nvda-do-that", []),
	("make this program usable for me, step by step", "make-this-program-usable", []),
	("write an add-on that says the time when I press nvda shift t, and check that it works", "write-an-add-on-with-checks", []),
	("my add-on stopped working, find the error and fix it", "fix-a-coded-add-on", []),
	("find the bug in your own code and fix it", "fix-visionclaw-itself", [["undo that"]]),
	("turn off the typing echo and read it back to me", "change-a-setting-safely", [["undo that"], ["off"], ["read the setting again"]]),
	("open notepad and make sure it really opened", "open-or-close-and-confirm", []),
	("tidy up my downloads folder with me", "tidy-a-folder", [["recycle bin"]]),
	("get grep and use it to find dentist in minutes.txt", "get-a-tool-and-use-it", []),
	# The owner's three.
	("open notepad, check the recycle bin, read the system tray, then tell me which version of nvda I have", True, [["12 items"], ["version"]]),
	("get grep and use it to find the word budget in plan.txt", "get-a-tool-and-use-it", [["budget"]]),
	("set the speech rate to 70 and read it back to me", "change-a-setting-safely", [["70"], ["undo that"]]),
	# The three chains of Phase 8, for the use cases.
	("turn on dark mode and read it back to me", "change-a-windows-setting-safely", [["undo that"]]),
	("look at nvda inside and out", "nvda-inside-and-out", []),
	("check my add-on code in myAddon.py", "check-add-on-code", []),
)


def main():
	sys.stdout.reconfigure(errors="replace")
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	chosen = {"backend": "auto", "visionModel": sys.argv[2] if len(sys.argv) > 2 else "",
		"coderModel": sys.argv[3] if len(sys.argv) > 3 else ""}
	stepwise = sys.argv[4] if len(sys.argv) > 4 else "auto"
	label = sys.argv[5] if len(sys.argv) > 5 else time.strftime("%H%M")
	cat = live.OneModelCatalog(folder, harness.visionMateData())
	if not cat.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	partners.setInstalled([partners.JAWS, partners.CLASSIC])
	rows = []
	started = time.time()
	try:
		for request, wanted, says in RUNS:
			asked, state = [], {}
			orch = orchestrator.Orchestrator(rt, live.makeRegistry(rt, state), lambda question, choices: asked.append(question) or 0,
				lambda: NOTEPAD, None)
			orch.stepwise = lambda: stepwise
			orch.memories = live.KEPT
			orch.program = lambda: "notepad"
			orch.skills = live.SKILLS
			orch.facts = lambda: {router.WEB: False, router.CONTROLLER: False, router.DIRECT: False}
			orch.chains = live.chainsFor(orch.registry)
			if live.understand is not None:
				orch.understanding = live.understand.Grammar(None)
			task = taskModule.Task(request)
			began = time.time()
			orch.run(task)
			chain = getattr(task, "chain", None)
			links = list(chain.links) if chain is not None else []
			done = [link for link in links if link.ended in ("done", "no")]
			isWanted = chain is not None and (wanted is True or chain.slug == wanted)
			answer = task.answer or ""
			missing = [group for group in says if not any(word.lower() in answer.lower() for word in group)]
			finished = task.state == taskModule.DONE and isWanted and len(done) == len([link for link in links if link.ended != "replaced"]) \
				and "could not be done" not in answer and not missing
			rows.append({"request": request, "wanted": wanted, "chain": (chain.slug or True) if chain is not None else False,
				"links": len(links), "done": len(done), "ended": [(link.id, link.job(), link.ended) for link in links],
				"finished": finished, "missing": missing, "questions": asked, "seconds": round(time.time() - began, 1),
				"state": task.state, "answer": answer, "models": len([1 for _t, kind, _l in task.log if kind == taskModule.THINK])})
			print(f"{'finished' if finished else 'NOT FINISHED':>12}  {request}")
			print(f"              chain: {rows[-1]['chain']}; links done: {len(done)} of {len(links)}; "
				f"{rows[-1]['seconds']} s; questions: {len(asked)}" + (f"; the answer lacks: {missing}" if missing else ""))
			for question in asked:
				print(f"              asked: {question}")
			for _seconds, kind, text in task.log:
				if kind == taskModule.STEP or (kind == taskModule.TALK and os.environ.get("VC_LOG")):
					print(f"              [{kind}] {text}")
			print(f"              ANSWER: {answer}\n", flush=True)
	finally:
		rt.stop()
	finished = sum(row["finished"] for row in rows)
	print(f"{label}: {finished} of {len(rows)} chains finished as wanted; {sum(row['done'] for row in rows)} of "
		f"{sum(row['links'] for row in rows)} links done; {sum(len(row['questions']) for row in rows)} questions to the user; "
		f"{time.time() - started:.0f} seconds.")
	with open(os.path.join(EVAL, f"results-chains-{label}.json"), "w", encoding="utf-8") as f:
		json.dump({"label": label, "models": chosen, "stepwise": stepwise, "rows": rows}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
	main()
