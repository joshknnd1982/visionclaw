# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Which of the user's own things a request means, by plain code (claw/finder.py), scored on tests/eval/find-things.json: the program, add-on or command, and what is to be done with it.

  python tests/eval_find.py [held] [--misses]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
from visionClaw.claw import cmdline, finder, goose  # noqa: E402

JOBS = {goose.RUN: "run", goose.TASK: "change", goose.CHANGES: "changes", goose.UNDO: "undo", goose.PUBLISH: "publish", goose.KEEP: "keep"}


def load():
	with open(os.path.join(harness.ROOT, "tests", "eval", "find-things.json"), encoding="utf-8") as f:
		found = json.load(f)
	finder.setThings([finder.Thing(item["name"], item["kind"], item["asked"], item["about"]) for item in found["things"]])
	goose.setState(True, goose.ASK_ME, [item["name"] for item in found["things"] if item["kind"] == "program"])
	return found["wordings"]


def read(request):
	"""(the job, the thing or things) of one request as VisionClaw reads it now."""
	finder.went(bool(request.get("just")))
	words = request["say"]
	addon = finder.addon(words)
	if addon:
		return "change", addon[0].name if len(addon) == 1 else [thing.name for thing in addon]
	found = goose.wish(words) or goose.unnamed(words)
	if found and found["job"] in JOBS:
		thing = list(found["among"]) if found.get("among") else found.get("project") or ("last" if found.get("last") else "")
		return "compile" if found.get("compile") else JOBS[found["job"]], thing
	line = cmdline.wish(words)
	if line and line.get("again"):
		return "again", line["again"][0] if len(line["again"]) == 1 else line["again"]
	return "", ""


def right(request):
	job, thing = read(request)
	first = finder.things(finder.PROGRAM)[0].name
	wanted = first if request.get("thing") == "last" and thing != "last" else request.get("thing", "")
	return job == request["job"] and (not job or thing == wanted), job, thing


if __name__ == "__main__":
	name = "held" if "held" in sys.argv else "dev"
	requests = [request for request in load() if request["set"] == name]
	misses = [(request, got) for request in requests for got in [right(request)] if not got[0]]
	print(f"{name}: {len(requests) - len(misses)} of {len(requests)}")
	if "--misses" in sys.argv:
		for request, (_right, job, thing) in misses:
			print(f"  {request['say']!r}: wanted {request['job'] or 'nothing'} {request.get('thing', '')}; got {job or 'nothing'} {thing}")
