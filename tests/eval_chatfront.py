# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message that asks to discuss the web page or document in front in the chat (Group 8b, idea 8 of
docs/PLAN-chatbot.md, chatfront.wish), on a set of messages written before the code was run on it: tests/eval/chat-front.json
(to write from) or chat-front-held.json (held out). A message is right where it is taken for idea 8 exactly when that is
expected (and chatdo.route sends it there), and kind, whole and what the rest asks are read as the set says. No model runs.

	python tests/eval_chatfront.py [chat-front-held] [-v]
"""
import json
import os
import sys
import types

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatfront
from visionClaw.claw.documents import model, onscreen

HERE = os.path.dirname(os.path.abspath(__file__))


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		self.doc = model.Document(self.path, os.path.splitext(name)[1][1:], os.path.splitext(name)[0])
		self.pieces = []


PAGE = types.SimpleNamespace(name="Example", path="", number=1, pieces=[], doc=model.Document(
	"", onscreen.ONSCREEN, "Example", [model.Block("heading", "Intro", 1), model.Block("paragraph", "Free shipping.")],
	info={"front": {"kind": chatfront.PAGE, "title": "Example", "app": "chrome", "address": ""}}))


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-front"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
		front = case.get("front", chatfront.PAGE)
		found = chatfront.wish(case["message"], files, front)
		way = chatdo.route(case["message"], files, None, front=front)
		expect = case["expect"]
		ok, why = True, ""
		if expect is None:
			ok = found is None and way.kind != chatdo.FRONT
			why = f"taken for {chatfront.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			if found is None or way.kind != chatdo.FRONT:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatfront.described(found)
				got["then"] = chatfront.thenKind(found, PAGE)
				for key in ("kind", "whole", "then"):
					if got.get(key) != expect.get(key):
						ok, why = False, f"{key} {got.get(key)!r}, not {expect.get(key)!r} (rest {found.rest!r})"
						break
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}: {chatfront.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; requests of idea 8 {asked[0]} of {asked[1]}, others left alone "
		f"{others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
