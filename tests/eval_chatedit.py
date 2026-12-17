# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a request to edit a document in the chat (Phase 7b of docs/PLAN-chatbot.md, chatedit.wish),
on a set of messages written before the code was run on it: tests/eval/chat-edit.json (to write from) or
chat-edit-held.json (held out). Each message is right where it is taken for an edit exactly when one is expected, and
every field the set names is read as the set says. No model runs.

	python tests/eval_chatedit.py [chat-edit-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatedit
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
	name = names[0] if names else "chat-edit"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, edits, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
		found = chatedit.wish(case["message"], files)
		way = chatdo.route(case["message"], files, None)
		expect = case["expect"]
		ok = True
		why = ""
		if expect is None:
			ok = (found is None or found.op == chatedit.UNCLEAR) and way.kind != chatdo.EDIT
			why = f"taken for {chatedit.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			edits[1] += 1
			if found is None or way.kind != chatdo.EDIT:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatedit.described(found)
				for key, value in expect.items():
					if key == "how":
						if value.lower() not in got.get("how", "").lower():
							ok, why = False, f"how {got.get('how')!r}"
					elif got.get(key) != value:
						ok, why = False, f"{key} {got.get(key)!r}, not {value!r}"
			edits[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}: {chatedit.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; edits {edits[0]} of {edits[1]}, others left alone {others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
