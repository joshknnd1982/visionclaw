# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Scores how well VisionClaw chooses the job for requests it was never tuned on (phase 5.1).

Each request of tests/eval/requests.json goes through VisionClaw's real planning, with the real model in the
bundled engine: splitting, the router, plain code's decisions, the brief, the model's choice, its check against the
words. The steps are not carried out, so it is fast and changes nothing. A request is right when it has as many parts
as expected and each part got one of the jobs that count as right for it. A question to the user is counted apart:
it is never wrong, and never right either, because the user had to decide.

The sets for chains of skills (requests-chain.json and after; an item has "chain") are scored for two things: whether
the request was worked as a chain where it must be, and as none where it must not ("chain": true, a chain's folder
name, or false), and whether the jobs that must be among its links are there, in order ("links"), or, for a request
that is no chain, the jobs of its parts ("expect"). The question before a long chain ("VisionClaw will do this in ...")
is the chain's own overview, not a doubt about what was meant, and is counted apart from the questions above.

  python -u tests/eval_routing.py MODELS [reasoning] [visionId] [coderId] [stepwise] [label]

The owner's own settings: MODELS = %APPDATA%/nvda/addons/visionClaw/data/models, auto, qwen3.5-9b,
qwen3.5-9b-coder, always. Results go to tests/eval/results-<label>.json; compare two labels with
  python tests/eval_routing.py --compare LABEL1 LABEL2
"""
import json
import os
import sys
import time

import harness

# VC_PLUGIN: another copy of the add-on to score, as the code of the last release unpacked from git, so that the
# same set is scored before and after a change.
if os.environ.get("VC_PLUGIN"):
	sys.modules["visionClaw"].__path__ = [os.environ["VC_PLUGIN"]]
import live_orchestrator as live  # noqa: E402
from visionClaw.claw import orchestrator, partners, router, runtime, tools
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")
# How the question before a long chain begins (claw/skillchain.OVERVIEW; written out, for a copy from before chains).
OVERVIEW = "VisionClaw will do this in"
NOTEPAD = "Program: notepad. Window title: notes.txt - Notepad. Focused control: edit, Text editor."
BROWSER = "Program: chrome. Window title: Weekly News - Google Chrome. Focused control: document, Weekly News. This is a web browser."


class Planner(orchestrator.Orchestrator):
	"""The orchestrator up to its plan: nothing is carried out."""

	def _runSteps(self, llm, task, request, params, start=0, stop=None):
		for step in task.steps:
			if step.tool != tools.ANSWER:
				step.status, step.result = taskModule.STEP_DONE, "(not run)"

	def _nextWays(self, llm, task, request, params):
		return

	def _answer(self, llm, task, request, params, spoken=None, taken=None):
		return ""


def partsOf(task):
	"""The jobs of a plan, one for each part, in order."""
	found, seen = [], []
	for step in task.steps:
		if step.tool == tools.ANSWER:
			continue
		if step.part not in seen:
			seen.append(step.part)
			found.append(step.recipe or "other")
	return found


def judge(got, expect):
	return len(got) == len(expect) and all(recipe in allowed for recipe, allowed in zip(got, expect))


def within(got, links):
	"""Whether the jobs that must be among a chain's links are there, in this order; others may stand between."""
	at = 0
	for allowed in links:
		while at < len(got) and got[at] not in allowed:
			at += 1
		if at >= len(got):
			return False
		at += 1
	return True


def judgeChain(item, got, chain):
	"""(whether the request was a chain where it must be and none where it must not, whether its jobs are right)."""
	want = item["chain"]
	slug = getattr(chain, "slug", "") if chain is not None else None
	chainRight = (chain is None) if want is False else (chain is not None and (want is True or slug == want))
	if "links" in item:
		jobsRight = within(got, item["links"])
	elif "expect" in item:
		jobsRight = judge(got, item["expect"])
	else:
		jobsRight = True
	return chainRight, jobsRight


def compare(first, second):
	a = {row["request"]: row for row in json.load(open(os.path.join(EVAL, f"results-{first}.json"), encoding="utf-8"))["rows"]}
	b = {row["request"]: row for row in json.load(open(os.path.join(EVAL, f"results-{second}.json"), encoding="utf-8"))["rows"]}
	for label, rows in ((first, a), (second, b)):
		right = sum(row["verdict"] == "right" for row in rows.values())
		asked = sum(row["verdict"] == "asked" for row in rows.values())
		print(f"{label}: {right} of {len(rows)} right, {asked} asked the user")
	for request in a:
		if request in b and a[request]["verdict"] != b[request]["verdict"]:
			print(f"  {a[request]['verdict']:>5} -> {b[request]['verdict']:<5} {request}  ({a[request]['got']} -> {b[request]['got']})")


def main():
	if sys.argv[1:2] == ["--compare"]:
		compare(sys.argv[2], sys.argv[3])
		return
	sys.stdout.reconfigure(errors="replace")
	folder = sys.argv[1] if len(sys.argv) > 1 else "no-models-folder"
	reasoning = sys.argv[2] if len(sys.argv) > 2 else "auto"
	chosen = {"backend": "auto", "visionModel": sys.argv[3] if len(sys.argv) > 3 else "",
		"coderModel": sys.argv[4] if len(sys.argv) > 4 else ""}
	stepwise = sys.argv[5] if len(sys.argv) > 5 else "auto"
	label = sys.argv[6] if len(sys.argv) > 6 else time.strftime("%H%M")
	cat = live.OneModelCatalog(folder, harness.visionMateData())
	if not cat.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	partners.setInstalled([partners.JAWS, partners.CLASSIC])
	# VC_SET: which set of tests/eval to score; requests (the first) unless it names another, as requests2.
	data = json.load(open(os.path.join(EVAL, os.environ.get("VC_SET", "requests") + ".json"), encoding="utf-8"))["requests"]
	only = [part.lower() for part in os.environ.get("VC_ONLY", "").split("|") if part]
	rows = []
	started = time.time()
	try:
		for item in data:
			request = item["request"]
			if only and not any(part in request.lower() for part in only):
				continue
			web = bool((item.get("facts") or {}).get("web"))
			# What must be so for the short words after a window's layout was told, or during a tour of one, to be about
			# it (claw/windowlearn.py): a request of the sets for it may say so (state: told or touring).
			try:
				from visionClaw.claw import windowlearn
				windowlearn.setState(told=item.get("state") == "told", touring=item.get("state") == "touring")
			except ImportError:
				pass
			asked = []
			orch = Planner(rt, live.makeRegistry(rt, {}), lambda question, choices: asked.append(question) or 0,
				lambda: BROWSER if web else NOTEPAD, None)
			orch.stepwise = lambda: stepwise
			orch.memories = live.KEPT
			orch.program = lambda: "chrome" if web else "notepad"
			orch.skills = live.SKILLS
			orch.facts = lambda: {router.WEB: web, router.CONTROLLER: False, router.DIRECT: False}
			# The chains of skills, checked against the stand-in tools (a copy from before chains has none).
			chains = getattr(live, "chainsFor", lambda registry: None)(orch.registry)
			if chains is not None:
				orch.chains = chains
			# What learned things do (tests/live_learning.py): only where VC_LEARNED names a folder of them.
			getattr(live, "learnedFor", lambda found: None)(orch)
			if live.understand is not None:
				orch.understanding = live.understand.Grammar(None)
			task = taskModule.Task(request, reasoning=reasoning)
			start = time.time()
			orch.run(task)
			got = partsOf(task)
			chain = getattr(task, "chain", None)
			# The overview before a long chain is the chain's own question, not a doubt about what was meant.
			overviews = [question for question in asked if question.startswith(OVERVIEW)]
			asked = [question for question in asked if not question.startswith(OVERVIEW)
				and not question.startswith("Which step should be left out")]
			row = {"request": request, "got": got, "asked": asked, "seconds": round(time.time() - start, 1), "state": task.state}
			if "chain" in item:
				if chain is not None:
					got = row["got"] = chain.jobs()
				chainRight, jobsRight = judgeChain(item, got, chain)
				verdict = "right" if chainRight and jobsRight and not asked else "asked" if asked else "wrong"
				row.update(chain=(chain.slug or True) if chain is not None else False, wanted=item["chain"],
					chainRight=chainRight, jobsRight=jobsRight, overview=bool(overviews),
					expect=item.get("links") or item.get("expect") or [])
				expected = f"  wanted chain {item['chain']}, got {row['chain']}; jobs {'right' if jobsRight else 'not right'}"
			else:
				verdict = "right" if judge(got, item["expect"]) and not asked else "asked" if asked else "wrong"
				row.update(expect=item["expect"], chain=(chain.slug or True) if chain is not None else False)
				expected = f"  expected {item['expect']}"
			row["verdict"] = verdict
			rows.append(row)
			print(f"{verdict:>5}  {request}  got {got}" + ("" if verdict == "right" else expected), flush=True)
			if verdict != "right" and os.environ.get("VC_LOG"):
				for _seconds, kind, text in task.log:
					if kind in (taskModule.TALK, taskModule.DETAIL):
						print(f"        [{kind}] {text[:300]}")
	finally:
		rt.stop()
	right = sum(row["verdict"] == "right" for row in rows)
	askedCount = sum(row["verdict"] == "asked" for row in rows)
	if any("chainRight" in row for row in rows):
		wanted = [row for row in rows if row.get("wanted")]
		others = [row for row in rows if "wanted" in row and not row["wanted"]]
		print(f"\nRequests that must be a chain: {sum(row['chainRight'] for row in wanted)} of {len(wanted)} were the chain wanted, "
			f"{sum(row['jobsRight'] for row in wanted)} of {len(wanted)} had the jobs that must be in it. "
			f"Requests that must be none: {sum(row['chainRight'] for row in others)} of {len(others)} were none, "
			f"{sum(row['jobsRight'] for row in others)} of {len(others)} had the right jobs. "
			f"The overview was asked {sum(bool(row.get('overview')) for row in rows)} times.")
	chained = [row["request"] for row in rows if "chainRight" not in row and row.get("chain")]
	if chained:
		print(f"\nWorked as a chain, {len(chained)}: " + "; ".join(chained))
	print(f"\n{label}: {right} of {len(rows)} right ({100 * right / max(1, len(rows)):.0f}%), "
		f"{askedCount} asked the user, {len(rows) - right - askedCount} wrong, in {time.time() - started:.0f} seconds.")
	with open(os.path.join(EVAL, f"results-{label}.json"), "w", encoding="utf-8") as f:
		json.dump({"label": label, "models": chosen, "stepwise": stepwise, "rows": rows}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
	main()
