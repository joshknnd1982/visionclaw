# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message about the suggestions after attaching (Group 8b, idea 16 of docs/PLAN-chatbot.md,
chathints.wish and chatdo.route), on a set written before the code: tests/eval/chat-hint.json (to write from) or
chat-hint-held.json (held out). A message is right where it is taken for the kind the set expects, or for none. No model runs.

	python tests/eval_chathints.py [chat-hint-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatdocs, chathints
from visionClaw.claw.documents import model

HERE = os.path.dirname(os.path.abspath(__file__))


def attached(name, kind, number=1):
	doc = model.Document(name, kind, name)
	if kind == "picture":
		doc.add(model.Block(model.PICTURE, "", address=model.Address(), picture={"file": True}))
		doc.info["ocr"] = ""
	else:
		doc.add(model.Block(model.PARAGRAPH, "The office opens at nine.", address=model.Address()))
	return chatdocs.Attached(name, doc, number)


def files(kind):
	return {"doc": [attached("Letter.docx", "docx")], "sheet": [attached("Budget.xlsx", "xlsx")],
		"picture": [attached("Beach.png", "picture")],
		"two": [attached("Old.docx", "docx"), attached("New.docx", "docx", 2)], "none": []}[kind]


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	name = names[0] if names else "chat-hint"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others = 0, [0, 0], [0, 0]
	for case in cases:
		found = chathints.wish(case["message"], files(case["files"]))
		got = found.kind if found is not None else None
		way = chatdo.route(case["message"], files(case["files"]), None)
		ok = got == case["expect"] and (way.kind == chatdo.HINT) == (case["expect"] is not None)
		right += ok
		tally = asked if case["expect"] else others
		tally[0] += ok
		tally[1] += 1
		if not ok or "-v" in sys.argv:
			print(("ok   " if ok else "MISS ") + f"{case['message']!r} ({case['files']}): {got}, route {way.kind}; wanted {case['expect']}")
	print(f"{name}: {right} of {len(cases)} right; asked for {asked[0]} of {asked[1]}, others left alone {others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
