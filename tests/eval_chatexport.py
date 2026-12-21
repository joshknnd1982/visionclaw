# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a request to save the whole chat as a document (Group 8b, idea 18 of docs/PLAN-chatbot.md,
chatexport.wish and chatdo.route), on a set written before the code: tests/eval/chat-export.json (to write from) or
chat-export-held.json (held out). No model runs.

	python tests/eval_chatexport.py [chat-export-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatexport

HERE = os.path.dirname(os.path.abspath(__file__))


def described(found):
	if found is None:
		return None
	parts = {"kind": found.ending, "folder": found.folder, "name": found.name, "choices": bool(found.choices),
		"unsupported": found.unsupported}
	return {key: value for key, value in parts.items() if value}


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	name = names[0] if names else "chat-export"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	asked, others = [0, 0], [0, 0]
	for case in cases:
		got = described(chatexport.wish(case["message"]))
		way = chatdo.route(case["message"], [], None)
		ok = got == case["expect"] and (way.kind == chatdo.EXPORT) == (case["expect"] is not None)
		tally = asked if case["expect"] else others
		tally[0] += ok
		tally[1] += 1
		if not ok or "-v" in sys.argv:
			print(("ok   " if ok else "MISS ") + f"{case['message']!r}: {got}, route {way.kind}; wanted {case['expect']}")
	print(f"{name}: {asked[0] + others[0]} of {len(cases)} right; asked for {asked[0]} of {asked[1]}, others left alone "
		f"{others[0]} of {others[1]}")
	return 0 if asked[0] + others[0] == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
