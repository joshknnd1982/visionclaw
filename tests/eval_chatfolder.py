# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message about many files at once in the chat (Group 8a, idea 1 of docs/PLAN-chatbot.md,
chatfolder.wish), on a set of messages written before the code was run on it: tests/eval/chat-folder.json (to write
from) or chat-folder-held.json (held out). A message is right where it is taken for a folder request exactly when one is
expected (and chatdo.route sends it there), and every field the set names is read as the set says. No model runs.

	python tests/eval_chatfolder.py [chat-folder-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatfolder
from visionClaw.claw.documents import model

HERE = os.path.dirname(os.path.abspath(__file__))


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		self.doc = model.Document(self.path, os.path.splitext(name)[1][1:], os.path.splitext(name)[0])
		self.pieces = []


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-folder"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
		found = chatfolder.wish(case["message"], files, folder=case["folder"])
		way = chatdo.route(case["message"], files, None, lastFolder=case["folder"])
		expect = case["expect"]
		ok, why = True, ""
		if expect is None:
			ok = found is None and way.kind != chatdo.FOLDER
			why = f"taken for {chatfolder.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			if found is None or way.kind != chatdo.FOLDER:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatfolder.described(found)
				for key, value in expect.items():
					wanted = value.lower() if key == "words" else value
					have = got.get(key, "").lower() if key == "words" else got.get(key)
					if have != wanted:
						ok, why = False, f"{key} {got.get(key)!r}, not {value!r}"
				for key, default in (("deep", False), ("length", "normal")):
					if key not in expect and got.get(key) != default:
						ok, why = False, f"{key} {got.get(key)!r}, not {default!r}"
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}: {chatfolder.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; folder requests {asked[0]} of {asked[1]}, others left alone "
		f"{others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
