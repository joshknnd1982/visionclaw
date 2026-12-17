# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of a message about a book, an e-mail or a zip in the chat (Group 8b, idea 10 of
docs/PLAN-chatbot.md, chatkinds.wish, and chatdocs.wish for a chapter read aloud), on a set of messages written before the
code was run on it: tests/eval/chat-kinds.json (to write from) or chat-kinds-held.json (held out). A message is right where
it is taken for idea 10 exactly when that is expected (and chatdo.route sends it there), with the kind, the file meant, the
book named, the field, the step or what is looked for as the set says; a chapter read aloud, summarized or the chapters
listed are right where Phase 2b's reader takes them with that chapter. No model runs.

	python tests/eval_chatkinds.py [chat-kinds-held] [-v]
"""
import json
import os
import sys

import harness  # noqa: F401
from visionClaw.claw import chatdo, chatdocs, chatkinds
from visionClaw.claw.documents import model

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = {".epub": "epub", ".eml": "email", ".zip": "zip"}


class Named:
	def __init__(self, name, number):
		self.name, self.path, self.number = name, os.path.join("C:\\x", name), number
		ending = os.path.splitext(name)[1].lower()
		self.doc = model.Document(self.path, KINDS.get(ending, ending[1:]), os.path.splitext(name)[0])
		self.pieces = []


def _same(got, want):
	return " ".join(str(got or "").lower().split()) == " ".join(str(want or "").lower().split())


def judge(case):
	"""(right, why) for one case."""
	files = [Named(file, at + 1) for at, file in enumerate(case["files"])]
	reading = bool(case.get("reading"))
	places = list(case.get("places") or ())
	found = chatkinds.wish(case["message"], files, reading, places)
	way = chatdo.route(case["message"], files, None, reading=reading, places=places)
	expect = case["expect"]
	if expect is None:
		if found is None and way.kind != chatdo.KINDS:
			return True, ""
		return False, f"taken for {chatkinds.described(found) if found else way.kind}"
	if "route" in expect:
		if found is not None or way.kind != chatdo.FILE:
			return False, f"route {way.kind}, kinds {chatkinds.described(found) if found else None}"
		got = chatdocs.wish(case["message"], files, reading)
		for key, kind in (("read", chatdocs.READ), ("summary", chatdocs.SUMMARY)):
			if key in expect:
				want = tuple(expect[key])
				if got is None or got.kind != kind or tuple(got.part or ()) != want:
					return False, f"{key}: {got!r}, not {want}"
		if "list" in expect and (got is None or got.kind != chatdocs.LIST or got.what != expect["list"]):
			return False, f"list: {got!r}"
		return True, ""
	if found is None or way.kind != chatdo.KINDS:
		return False, f"not taken (route {way.kind})"
	got = chatkinds.described(found)
	for key in ("kind", "file", "name", "field", "step", "what"):
		if key in expect:
			if key in ("name", "what") and _same(got.get(key), expect[key]):
				continue
			if got.get(key) != expect[key]:
				return False, f"{key} {got.get(key)!r}, not {expect[key]!r}"
	return True, ""


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	loud = "-v" in sys.argv
	name = names[0] if names else "chat-kinds"
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		cases = json.load(handle)["items"]
	right, asked, others, misses = 0, [0, 0], [0, 0], []
	for case in cases:
		ok, why = judge(case)
		if case["expect"] is None:
			others[1] += 1
			others[0] += ok
		else:
			asked[1] += 1
			asked[0] += ok
		right += ok
		if not ok:
			misses.append(f"MISS {case['message']!r}: {why}")
		elif loud:
			print(f"ok   {case['message']!r}")
	for line in misses:
		print(line)
	print(f"{name}: {right} of {len(cases)} right; requests of idea 10 {asked[0]} of {asked[1]}, others left alone "
		f"{others[0]} of {others[1]}")
	return 0 if right == len(cases) else 1


if __name__ == "__main__":
	sys.exit(main())
