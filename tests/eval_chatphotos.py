# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message about a folder of photos in the chat (Group 8b, idea 13 of docs/PLAN-chatbot.md,
chatphotos.wish), on a set of messages written before the code was run on it: tests/eval/chat-photos.json (to write from) or
chat-photos-held.json (held out). A message is right where it is taken for photos exactly when the set expects it (and
chatdo.route sends it there), and every field the set names is read as the set says: describing, finding or saving; which
photos (this folder, one named, one of the user's own, a path, the attached pictures, the ones described before); subfolders;
what is looked for; the kind of file the captions are saved as. No model runs.

	python tests/eval_chatphotos.py [chat-photos-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatphotos, chatpics
from visionClaw.claw.documents import model

HERE = os.path.dirname(os.path.abspath(__file__))


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		kind = chatpics.PICTURE if chatpics.isPicture(name) else os.path.splitext(name)[1][1:]
		self.doc = model.Document(self.path, kind, os.path.splitext(name)[0])
		self.pieces = []


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-photos"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
		described = case.get("described", False)
		found = chatphotos.wish(case["message"], files, described)
		way = chatdo.route(case["message"], files, None, photos=described)
		expect = case["expect"]
		ok, why = True, ""
		where = " (photos described)" if described else ""
		if expect is None:
			ok = found is None and way.kind != chatdo.PHOTOS
			why = f"taken for {chatphotos.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			if found is None or way.kind != chatdo.PHOTOS:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatphotos.described(found)
				for key, value in expect.items():
					if got.get(key) != value:
						ok, why = False, f"{key} {got.get(key)!r}, not {value!r}"
						break
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}{where}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}{where}: {chatphotos.described(found) if found else None}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; photos {asked[0]} of {asked[1]}, others left alone {others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
