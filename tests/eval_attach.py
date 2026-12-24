# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Where a request with attached files goes, by plain code (claw/attached.py), scored on tests/eval/attach-ways.json: a coding task for Goose, a program taken
apart, the one file run or built, or the chat.

  python tests/eval_attach.py [held] [--misses]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
from visionClaw.claw import attached, finder, goose  # noqa: E402

FOLDER = "C:\\Users\\someone\\Documents\\Things"


def load():
	with open(os.path.join(harness.ROOT, "tests", "eval", "attach-ways.json"), encoding="utf-8") as f:
		return json.load(f)["wordings"]


def read(request):
	"""The way one request goes as VisionClaw reads it now."""
	finder.setThings([])
	finder.went(False)
	goose.setState(True, goose.ASK_ME, [])
	paths = [os.path.join(FOLDER, name) for name in request["files"]]
	attached.setNow(paths)
	try:
		return attached.way(request["say"], paths)[0]
	finally:
		attached.setNow(())


def score(name):
	requests = [request for request in load() if request["set"] == name]
	return requests, [(request, got) for request in requests for got in [read(request)] if got != request["way"]]


if __name__ == "__main__":
	name = "held" if "held" in sys.argv else "dev"
	requests, misses = score(name)
	print(f"{name}: {len(requests) - len(misses)} of {len(requests)}")
	if "--misses" in sys.argv:
		for request, got in misses:
			print(f"  {request['say']!r} with {', '.join(request['files'])}: wanted {request['way']}; got {got}")
