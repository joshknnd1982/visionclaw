# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of the words about a private chat (Group 8b, idea 19 of docs/PLAN-chatbot.md, chatprivate.wish, through
chat.wish), on a set written before the code: tests/eval/chat-private.json (to write from) or chat-private-held.json (held out).
No model runs.

	python tests/eval_chatprivate.py [chat-private-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chat, chatprivate

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	name = names[0] if names else "chat-private"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right = 0
	for case in cases:
		got = chatprivate.wish(case["message"])
		kind, detail = chat.wish(case["message"])
		ok = got == case["expect"] and (kind == chat.PRIVATE) == (got is not None) and (got is None or detail == got)
		right += ok
		if not ok or "-v" in sys.argv:
			print(("ok   " if ok else "MISS ") + f"{case['message']!r}: {got}, {kind}; wanted {case['expect']}")
	print(f"{name}: {right} of {len(cases)} right")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
