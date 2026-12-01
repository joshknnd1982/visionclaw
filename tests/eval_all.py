# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Runs every routing set and every answer set with the real model, one after the other, under one tag, so that the
code before a change and the code after it are measured the same way; and compares two tags request by request.

  python -u tests/eval_all.py TAG MODELS [visionId] [coderId]
  python tests/eval_all.py --compare TAG1 TAG2

TAG goes into the labels: tests/eval/results-TAG-<set>.json for a routing set (tests/eval_routing.py, the user's
setting "one question at a time" on, as the owner has it) and tests/eval/results-answers-TAG-<set>-<mode>.json for an
answer set (tests/eval_answers.py), once with that setting on (always) and once on Automatic (auto), where the
model words the answer itself. VC_PLUGIN, as for those scripts, scores another copy of the add-on: for the code as
it was, unpack the last commit with  git archive HEAD addon/globalPlugins/visionClaw | tar -x -C FOLDER  and set
VC_PLUGIN=FOLDER/addon/globalPlugins/visionClaw. A run imports the code when each set starts, so do not change the
code while it runs. Only one live test at a time: the graphics card is shared.

First used on 2026-11-20 with Qwen3.5 9B for both jobs: all of it takes about 15 minutes, and two runs of the
same code gave the same verdict for every request and the same words for every answer.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")
ROUTING = ("requests", "requests2", "requests3", "requests4", "requests5", "requests6", "requests-ten", "requests-ten2",
	"requests-place", "requests-place2",
	# The set for PowerShell jobs (Phase 3 of docs/skillschain.md). A tag from before those jobs existed does not have
	# it; the comparison then leaves it out.
	"requests-ps",
	# The second set for PowerShell jobs (Phase 4), which also has requests no ability does.
	"requests-ps2",
	# The set for tools (Phase 5): what was downloaded, a download, a removal, the closest similar, a tool named.
	"requests-ps4",
	# The sets for chains of skills (Phase 7): whether a request became the chain it must, or none, and whether the
	# jobs that must be among its links are there (tests/eval_routing.py scores an item that has "chain" that way).
	"requests-chain", "requests-chain2",
	# The sets for the use cases of Phase 8: settings of Windows, programs, a program and NVDA from outside, an add-on's
	# code, VisionClaw's own files, and the chains made for them; requests-use2 is the held-out one.
	"requests-use", "requests-use2",
	# The sets for the last-resort native helpers of Phase 8b: which requests reach a helper job, and many more that
	# must reach none; requests-native2 is the held-out one.
	"requests-native", "requests-native2",
	# The sets for learning how a window is laid out, quick or deep (phase 3.74): which requests reach learn_layout, and
	# which must stay with the older jobs; requests-learn2 is the held-out one.
	"requests-learn", "requests-learn2")
# answers-learn: the words of the answers about a made-up window's layout (tests/layoutstandin.py).
ANSWERS = ("answers", "answers-held", "answers-held2", "answers-held3", "answers-learn")
MODES = ("always", "auto")


def rows(label, answers=False):
	path = os.path.join(EVAL, ("results-answers-" if answers else "results-") + label + ".json")
	if not os.path.isfile(path):
		return None
	with open(path, encoding="utf-8") as f:
		return {row["request"]: row for row in json.load(f)["rows"]}


def labels(tag):
	"""(label, whether it is an answer set, what it is called) for everything a tag holds."""
	found = [(f"{tag}-{name}", False, f"routing {name}") for name in ROUTING]
	found += [(f"{tag}-{name}-{mode}", True, f"answers {name}, {mode}") for mode in MODES for name in ANSWERS]
	return found


def summary(tag):
	"""How many were right in each set of a tag, and in all."""
	right = total = 0
	for label, answers, name in labels(tag):
		found = rows(label, answers)
		if found is None:
			print(f"  {name}: not run")
			continue
		good = sum(row["verdict"] == "right" for row in found.values())
		asked = sum(row["verdict"] == "asked" for row in found.values())
		print(f"  {name}: {good} of {len(found)} right" + (f", {asked} asked the user" if asked else ""))
		right, total = right + good, total + len(found)
	print(f"  {tag} in all: {right} of {total} right")


def compare(first, second):
	"""Every request whose verdict, job or answer differs between two tags."""
	for tag in (first, second):
		print(f"{tag}:")
		summary(tag)
	better = worse = other = 0
	for (labelA, answers, name), (labelB, _answers, _name) in zip(labels(first), labels(second)):
		a, b = rows(labelA, answers), rows(labelB, answers)
		if a is None or b is None:
			continue
		for request in a:
			if request not in b:
				continue
			was, now = a[request], b[request]
			if was["verdict"] != now["verdict"]:
				if now["verdict"] == "right":
					better += 1
				elif was["verdict"] == "right":
					worse += 1
				else:
					other += 1
				print(f"\n{name}: {was['verdict']} -> {now['verdict']}: {request}")
			elif answers and was["answer"] != now["answer"]:
				other += 1
				print(f"\n{name}: still {now['verdict']}, other words: {request}")
			elif not answers and was["got"] != now["got"]:
				other += 1
				print(f"\n{name}: still {now['verdict']}, another job: {request}")
			else:
				continue
			for row in (was, now):
				print("    " + (str(row.get("answer")) if answers else str(row.get("got"))))
	print(f"\nFrom {first} to {second}: {better} better, {worse} worse, {other} changed without becoming right or wrong.")


def main():
	sys.stdout.reconfigure(errors="replace")
	if sys.argv[1:2] == ["--compare"]:
		compare(sys.argv[2], sys.argv[3])
		return
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	tag, models = sys.argv[1], sys.argv[2]
	vision = sys.argv[3] if len(sys.argv) > 3 else "qwen3.5-9b"
	coder = sys.argv[4] if len(sys.argv) > 4 else "qwen3.5-9b-coder"
	started = time.time()
	runs = [("eval_routing.py", name, "always", f"{tag}-{name}") for name in ROUTING]
	runs += [("eval_answers.py", name, mode, f"{tag}-{name}-{mode}") for mode in MODES for name in ANSWERS]
	for script, name, mode, label in runs:
		print(f"=== {script} {name} {mode}", flush=True)
		env = dict(os.environ, VC_SET=name)
		subprocess.run([sys.executable, "-u", os.path.join(HERE, script), models, "auto", vision, coder, mode, label],
			cwd=os.path.dirname(HERE), env=env)
	print(f"\n{tag}, in {time.time() - started:.0f} seconds:")
	summary(tag)


if __name__ == "__main__":
	main()
