# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message that sends the chat's answer to a program (Group 8b, idea 14 of docs/PLAN-chatbot.md,
chatsend.wish), on a set of messages written before the code was run on it: tests/eval/chat-send.json (to write from) or
chat-send-held.json (held out). A message is right where it is taken for sending exactly when the set expects it (and
chatdo.route sends it there), and every field the set names is read as the set says: which answer, which part, where. No
model runs.

	python tests/eval_chatsend.py [chat-send-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatsend

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-send"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		found = chatsend.wish(case["message"])
		way = chatdo.route(case["message"], [], None)
		expect = case["expect"]
		ok, why = True, ""
		where = "" if case.get("answer", True) else " (no answer yet)"
		if expect is None:
			ok = found is None and way.kind != chatdo.SEND
			why = f"taken for {chatsend.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			if found is None or way.kind != chatdo.SEND:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatsend.described(found)
				for key, value in expect.items():
					if got.get(key) != value:
						ok, why = False, f"{key} {got.get(key)!r}, not {value!r}"
						break
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}{where}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}{where}: {chatsend.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; sent {asked[0]} of {asked[1]}, others left alone {others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
