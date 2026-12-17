# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message about a recording in the chat (Group 8b, idea 9 of docs/PLAN-chatbot.md,
chatsound.wish), on a set of messages written before the code was run on it: tests/eval/chat-sound.json (to write from) or
chat-sound-held.json (held out). A message is right where it is taken for idea 9 exactly when that is expected (and
chatdo.route sends it there), with the kind, the recording meant, the kind of file to save and what a question asks as the
set says. No model runs.

	python tests/eval_chatsound.py [chat-sound-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatsound
from visionClaw.claw.documents import model

HERE = os.path.dirname(os.path.abspath(__file__))


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		kind = chatsound.KIND if chatsound.isSound(name) else os.path.splitext(name)[1][1:]
		self.doc = model.Document(self.path, kind, os.path.splitext(name)[0])
		self.pieces = []


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-sound"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
		found = chatsound.wish(case["message"], files)
		way = chatdo.route(case["message"], files, None)
		expect = case["expect"]
		ok, why = True, ""
		if expect is None:
			ok = found is None and way.kind != chatdo.SOUND
			why = f"taken for {chatsound.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			if found is None or way.kind != chatdo.SOUND:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatsound.described(found)
				item = next((one for one in files if chatsound.isSound(one.name)), None)
				got["then"] = chatsound.thenKind(found, item)
				for key in ("kind", "file", "ending", "then"):
					if key in expect and got.get(key) != expect[key]:
						ok, why = False, f"{key} {got.get(key)!r}, not {expect[key]!r}"
						break
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}: {chatsound.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; requests of idea 9 {asked[0]} of {asked[1]}, others left alone "
		f"{others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
