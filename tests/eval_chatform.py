# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message that asks to fill in a form in the chat (Group 8a, idea 5 of docs/PLAN-chatbot.md:
chatform.wish, and chatform.given for the values a message gives for a form's fields), on a set written before the code
was run on it: tests/eval/chat-form.json (to write from) or chat-form-held.json (held out). A message of "items" is right
where it is taken for idea 5 exactly when that is expected (and chatdo.route sends it there), and every field the set
names is read as the set says. A message of "facts" is right where the values, the ticked boxes and the fields never
filled are exactly as the set says. No model runs.

	python tests/eval_chatform.py [chat-form-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatform
from visionClaw.claw.documents import forms, model

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = {"text": forms.TEXT, "check": forms.CHECK, "radio": forms.RADIO, "choice": forms.CHOICE}
TODAY = "December 17, 2026"


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		self.doc = model.Document(self.path, os.path.splitext(name)[1][1:], os.path.splitext(name)[0])
		self.pieces = []


def fieldsOf(spec):
	return [forms.Field(f"f{at}", one["label"], KINDS[one.get("kind", "text")], options=one.get("options", ()),
		value=False if one.get("kind") == "check" else "") for at, one in enumerate(spec)]


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-form"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		data = json.load(handle)
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in data["items"]:
		files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
		found = chatform.wish(case["message"], files)
		way = chatdo.route(case["message"], files, None)
		expect = case["expect"]
		ok, why = True, ""
		if expect is None:
			ok = found is None and way.kind != chatdo.FILL
			why = f"taken for {chatform.described(found) if found else way.kind}"
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			if found is None or way.kind != chatdo.FILL:
				ok, why = False, f"not taken (route {way.kind})"
			else:
				got = chatform.described(found)
				for key, value in expect.items():
					if got.get(key, False if key == "named" else None) != value:
						ok, why = False, f"{key} {got.get(key)!r}, not {value!r}"
						break
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}: {chatform.described(found) if found else None}")
	factsRight = 0
	for case in data["facts"]:
		fields = fieldsOf(case["form"])
		got = chatform.describedFacts(chatform.given(case["message"], fields, TODAY), TODAY)
		want = {"values": case["values"], "ticked": case.get("ticked", []), "never": case.get("never", [])}
		ok = (got["values"] == want["values"] and sorted(got["ticked"]) == sorted(want["ticked"])
			and sorted(got["never"]) == sorted(want["never"]))
		factsRight += ok
		if not ok:
			misses.append(f"MISS facts {case['message']!r}: got {got}, not {want}")
		elif loud:
			print(f"ok   facts {case['message']!r}: {got}")
	for line in misses:
		print(line)
	total = len(data["items"]) + len(data["facts"])
	print(f"{name}: {right + factsRight} of {total} right; forms filled in {asked[0]} of {asked[1]}, others left alone "
		f"{others[0]} of {others[1]}, values read {factsRight} of {len(data['facts'])}")
	return 0 if right + factsRight == total else 1


if __name__ == "__main__":
	sys.exit(main())
