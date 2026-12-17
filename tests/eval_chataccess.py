# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message that asks to check or fix a document's accessibility in the chat (Group 8a, idea 3
of docs/PLAN-chatbot.md, chataccess.wish), on a set of messages written before the code was run on it:
tests/eval/chat-access.json (to write from) or chat-access-held.json (held out). A message is right where it is taken for
an accessibility check or fix exactly when one is expected (and chatdo.route sends it there), and every field the set
names is read as the set says. No model runs.

	python tests/eval_chataccess.py [chat-access-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chataccess, chatdo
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
	name = names[0] if names else "chat-access"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
		after = case.get("after", False)
		found = chataccess.wish(case["message"], files, checked=after)
		way = chatdo.route(case["message"], files, None, checked=after)
		expect = case["expect"]
		ok, why = True, ""
		if expect is None:
			ok = found is None and way.kind != chatdo.ACCESS
			why = f"taken for {chataccess.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			# Fixing a PDF makes an accessible document of it since Group 8a's idea 4: the route sends it there by design.
			pdf = way.kind == chatdo.SCAN and expect.get("kind") == "fix" and str(expect.get("file", "")).lower().endswith(".pdf")
			if found is None or (way.kind != chatdo.ACCESS and not pdf):
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chataccess.described(found)
				for key, value in expect.items():
					if got.get(key) != value:
						ok, why = False, f"{key} {got.get(key)!r}, not {value!r}"
						break
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}: {chataccess.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; accessibility requests {asked[0]} of {asked[1]}, others left alone "
		f"{others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
