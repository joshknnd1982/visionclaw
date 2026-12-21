# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""Whether words typed into the Ask window or the description window's question box mean "Continue in chat" (Group 8b, idea
15 of docs/PLAN-chatbot.md, chatfrom.wish), by plain code, on a set written before the code: tests/eval/chat-from.json (to
write from) or chat-from-held.json (held out). No model runs.

	python tests/eval_chatfrom.py [chat-from-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatfrom

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	name = names[0] if names else "chat-from"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	tally = {True: [0, 0], False: [0, 0]}
	for case in cases:
		found = chatfrom.wish(case["message"])
		ok = found == case["expect"]
		tally[case["expect"]][0] += ok
		tally[case["expect"]][1] += 1
		if not ok or "-v" in sys.argv:
			print(("ok   " if ok else "MISS ") + f"{case['message']!r}: {'taken' if found else 'not taken'}")
	right = tally[True][0] + tally[False][0]
	print(f"{name}: {right} of {len(cases)} right; asked for {tally[True][0]} of {tally[True][1]}, others left alone "
		f"{tally[False][0]} of {tally[False][1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
