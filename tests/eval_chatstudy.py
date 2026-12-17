# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message in study mode in the chat (Group 8b, idea 12 of docs/PLAN-chatbot.md, chatstudy.wish),
on a set of messages written before the code was run on it: tests/eval/chat-study.json (to write from) or
chat-study-held.json (held out). A message is right where it is taken for study mode exactly when the set expects it (and
chatdo.route sends it there), and every field the set names is read as the set says: starting a quiz or flash cards, which
document, which part, how many, a list for others; while a question waits, the user's answer and the study's own words; after
a quiz ended, saving, the ones missed, again. No model runs.

	python tests/eval_chatstudy.py [chat-study-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatstudy
from visionClaw.claw.documents import model

HERE = os.path.dirname(os.path.abspath(__file__))


class Named:
	def __init__(self, name, number, text=""):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		self.doc = model.Document(self.path, os.path.splitext(name)[1][1:], os.path.splitext(name)[0])
		if text:
			self.doc.blocks.append(model.Block(model.PARAGRAPH, text, address=model.Address(paragraph=1)))
		self.pieces = []


class Study:
	"""A study as the set names it: a question waiting ("asking") or the quiz ended ("ended")."""

	def __init__(self, state, mode=chatstudy.QUIZ):
		self.state, self.mode = state, mode
		self.ended = state == "ended"

	def asking(self):
		return self.state == "asking"


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-study"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		texts = case.get("texts") or {}
		files = [Named(file, at + 1, texts.get(file, "")) for at, file in enumerate(case["files"])]
		fresh = case.get("fresh", False)
		study = Study(case["study"], case.get("mode", chatstudy.QUIZ)) if case.get("study") else None
		found = chatstudy.wish(case["message"], files, study, justAttached=fresh)
		way = chatdo.route(case["message"], files, None, justAttached=fresh, study=study)
		expect = case["expect"]
		ok, why = True, ""
		where = f" ({case['study']})" if case.get("study") else ""
		if expect is None:
			ok = found is None and way.kind != chatdo.STUDY
			why = f"taken for {chatstudy.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			if found is None or way.kind != chatdo.STUDY:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatstudy.described(found)
				for key, value in expect.items():
					if got.get(key) != value:
						ok, why = False, f"{key} {got.get(key)!r}, not {value!r}"
						break
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}{where}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}{where}: {chatstudy.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; study {asked[0]} of {asked[1]}, others left alone {others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
