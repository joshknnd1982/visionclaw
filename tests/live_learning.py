# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""What learned things do to a real model (docs/skillschain.md, Part 11, section 11). Needs the engine and a model.

  python -u tests/live_learning.py MODELS sets [visionId] [coderId] [--without TAG] [--tag TAG]
  python -u tests/live_learning.py MODELS lines [visionId] [coderId]
  python tests/live_learning.py --compare TAG_WITHOUT TAG_WITH

sets: every routing set and every answer set (tests/eval_all.py) is run WITH a fixed folder of learned things, under
the tag p7b-learned, and compared request by request with a run without them: the tag given after --without, or a
fresh run under the tag p7b-plain. --tag names another tag than p7b-learned for the run with them, so that a
measurement with another model does not write over the first one's results. The fixed learned things are written by this script, as VisionClaw would write
them (the instructions are VisionClaw's own fixed sentences; the memory is its fixed sentence for a choice):
  - two learned instructions for answers: short answers, and the key first;
  - one memory VisionClaw noticed: what is already on this computer over a download.
While the sets run the curator is frozen: what is there is given as always, and nothing new is learned. The rule for
this measurement: learned things must make nothing worse; where they do, that store stays off by default, and
docs/STATUS.md says so. Beside right and wrong it says how long the answers are with and without, since the first
instruction asks for short answers.

lines: the real model words one instruction for corrections that fit none of VisionClaw's fixed sentences, as it is
asked in real use (curator.LINE_SYSTEM), and plain code keeps the line or not (curator.checked). Every line the model
proposed is printed with what plain code made of it: read them all. Nothing is written anywhere.

Only one live test at a time: the graphics card is shared."""
import json
import os
import subprocess
import sys
import atexit
import shutil
import tempfile
import time

import harness
import live_orchestrator as live
from visionClaw.claw import curator, learned, policy, runtime
from visionClaw.claw import task as taskModule
from visionClaw.claw.catalog import VISION
from visionClaw.claw.llm import LLM

HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.join(HERE, "eval")
WITH, PLAIN = "p7b-learned", "p7b-plain"
# The learned things the sets are run with: VisionClaw's own fixed sentences, as it would have written them.
LINES = [line for key, _part, _phrases, line in curator.WORDING if key in ("short", "keysfirst")]
OBSERVED = [sentence for _group, key, _question, _choice, sentence in curator.OBSERVED if key == "download-closest"]
# Corrections that fit no fixed sentence, three wordings of each, as a user would say them over a few days.
CORRECTIONS = (
	["stop saying certainly at the start", "please stop saying certainly at the start", "stop saying certainly at the start of every answer"],
	["don't start with of course", "do not start with of course", "please don't start with of course"],
	["stop repeating my question back to me", "please stop repeating my question", "stop repeating my question back to me every time"],
	["stop telling me to ask again", "please stop telling me to ask again at the end", "stop telling me to ask again"],
	["don't say the word simply", "stop using the word simply", "please stop using the word simply"],
	["stop reading out the whole path of a file", "please stop reading out the whole path", "stop reading out the whole path of a file every time"],
	["stop adding a summary at the end", "don't add a summary at the end", "please stop adding a summary at the end"],
	["stop calling me user", "please stop calling me user", "do not call me user"],
)


def folderOfLearned():
	"""A data folder with the fixed learned things, as the curator writes them."""
	data = tempfile.mkdtemp(prefix="visionclaw-live-learning-")
	atexit.register(shutil.rmtree, data, True)  # a test cleans up after itself (CLAUDE.md, the rule on cleaning up)
	lines = learned.PromptLines(os.path.join(data, learned.FOLDER))
	for number, line in enumerate(LINES):
		lines.add("speaking", line, ("short", "keysfirst")[number], "from 3 requests on 2 days")
	with open(os.path.join(data, "observed.txt"), "w", encoding="utf-8") as f:
		f.write("\n".join(OBSERVED) + "\n")
	return data


def rows(label, answers):
	path = os.path.join(EVAL, ("results-answers-" if answers else "results-") + label + ".json")
	if not os.path.isfile(path):
		return None
	with open(path, encoding="utf-8") as f:
		return {row["request"]: row for row in json.load(f)["rows"]}


def lengths(without, withThem):
	"""How long the answers the model worded are, with and without the learned things, in words."""
	import eval_all
	print("\nHow long the answers are that the model words (the sets on Automatic), in words:")
	for name in eval_all.ANSWERS:
		first, second = rows(f"{without}-{name}-auto", True), rows(f"{withThem}-{name}-auto", True)
		if first is None or second is None:
			print(f"  {name}: not run for both")
			continue
		shared = [request for request in first if request in second]
		before = sum(len(str(first[request].get("answer") or "").split()) for request in shared)
		after = sum(len(str(second[request].get("answer") or "").split()) for request in shared)
		shorter = sum(len(str(second[r].get("answer") or "").split()) < len(str(first[r].get("answer") or "").split()) for r in shared)
		print(f"  {name}: {before / max(1, len(shared)):.1f} words an answer without, {after / max(1, len(shared)):.1f} with; "
			f"{shorter} of {len(shared)} answers are shorter with them")


def sets(models, vision, coder, without, withThem=WITH):
	import eval_all
	data = folderOfLearned()
	print(f"The learned things, in {data}:")
	for line in LINES:
		print(f"  instruction for answers: {line}")
	for line in OBSERVED:
		print(f"  memory VisionClaw noticed: {line}")
	if not without:
		without = PLAIN
		subprocess.run([sys.executable, "-u", os.path.join(HERE, "eval_all.py"), PLAIN, models, vision, coder],
			cwd=os.path.dirname(HERE), env={key: value for key, value in os.environ.items() if key != "VC_LEARNED"})
	subprocess.run([sys.executable, "-u", os.path.join(HERE, "eval_all.py"), withThem, models, vision, coder],
		cwd=os.path.dirname(HERE), env=dict(os.environ, VC_LEARNED=data))
	eval_all.compare(without, withThem)
	lengths(without, withThem)


def lines(models, vision, coder):
	chosen = {"backend": "auto", "visionModel": vision, "coderModel": coder}
	cat = live.OneModelCatalog(models, harness.visionMateData())
	if not cat.installed(VISION):
		sys.exit("No model found.")
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	kept = 0
	try:
		llm = LLM(rt, taskModule.Task("word one instruction"))
		for requests in CORRECTIONS:
			started = time.time()
			try:
				wrote = llm.json(policy.LEAD, curator.LINE_SYSTEM, curator.lineQuestion(requests), curator.LINE_SCHEMA,
					maxTokens=curator.LINE_TOKENS).get("line")
			except Exception as e:
				wrote = f"(no line: {type(e).__name__}: {e})"
			line = curator.checked(wrote, *requests)
			kept += bool(line)
			print(f"The user said: {requests}")
			print(f"  the model wrote: {wrote!r}  ({time.time() - started:.1f}s)")
			print("  plain code " + (f"keeps it: {line!r}" if line else "does not keep it; the instruction is then the user's own words: "
				+ repr(f"The user asked more than once: {requests[-1]}.")), flush=True)
	finally:
		rt.stop()
	print(f"\nPlain code kept {kept} of {len(CORRECTIONS)} lines the model worded. Read every one of them above.")


def main():
	sys.stdout.reconfigure(errors="replace")
	if sys.argv[1:2] == ["--compare"]:
		import eval_all
		eval_all.compare(sys.argv[2], sys.argv[3])
		lengths(sys.argv[2], sys.argv[3])
		return
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
	without = sys.argv[sys.argv.index("--without") + 1] if "--without" in sys.argv else ""
	if without and without in args:
		args.remove(without)
	tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else WITH
	if tag in args:
		args.remove(tag)
	models, what = args[0], args[1]
	vision = args[2] if len(args) > 2 else "qwen3.5-9b"
	coder = args[3] if len(args) > 3 else "qwen3.5-9b-coder"
	if what == "lines":
		lines(models, vision, coder)
	else:
		sets(models, vision, coder, without, tag)


if __name__ == "__main__":
	main()
