# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.
"""What plain code reads of "are you sure?" in the chat, and what it finds of the parts of an answer (Group 8b, idea 17 of
docs/PLAN-chatbot.md, claw/chatsure.py), on sets written before the code. No model runs: tests/live_chatsure.py puts the parts
plain code cannot tell to a real one.

	python tests/eval_chatsure.py [chat-sure-held | sure-claims | sure-claims-held] [-v]
"""
import builtins
import json
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw import chatmore  # noqa: E402
from visionClaw.claw import chatsure  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ANSWER = "You have to give 30 days of notice. Dogs are welcome."


def load(name):
	with open(os.path.join(HERE, "eval", name + ".json"), encoding="utf-8") as handle:
		return json.load(handle)


def basisOf(kind):
	kinds = {"file": chatsure.FILES, "web": chatsure.WEB, "picture": chatsure.PICTURE, "plain": chatsure.PLAIN,
		"own": chatsure.OWN, "done": chatsure.TOLD}
	return None if kind == "none" else chatsure.Basis(kinds[kind], types.SimpleNamespace(text=ANSWER), "how much notice?", "Lease.md")


def sourcesOf(document):
	"""The document's passages, each under its heading, as an attached file gives them."""
	from visionClaw.claw import chatdocs
	from visionClaw.claw import documents
	folder = tempfile.mkdtemp(prefix="vc-eval-sure-")
	try:
		path = os.path.join(folder, document["name"])
		with open(path, "w", encoding="utf-8") as handle:
			handle.write(document["text"])
		item = chatdocs.Attached(path, documents.read(path), 1)
	finally:
		shutil.rmtree(folder, ignore_errors=True)
	return chatmore.More.fileBasis(None, None, "", [item]).sources()


def main():
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	name = names[0] if names else "chat-sure"
	verbose = "-v" in sys.argv
	if name.startswith("chat-"):
		cases = load(name)["items"]
		right, asked, others = 0, [0, 0], [0, 0]
		for case in cases:
			got = chatsure.wish(case["message"], basisOf(case["basis"])) is not None
			ok = got == case["expect"]
			right += ok
			tally = asked if case["expect"] else others
			tally[0] += ok
			tally[1] += 1
			if not ok or verbose:
				print(("ok   " if ok else "MISS ") + f"{case['message']!r} ({case['basis']}): {got}; wanted {case['expect']}")
		print(f"{name}: {right} of {len(cases)} right; asked for {asked[0]} of {asked[1]}, others left alone {others[0]} of {others[1]}")
		return 0 if right == len(cases) else 1
	told = wrong = total = 0
	for document in load(name)["documents"]:
		sources = sourcesOf(document)
		for case in document["claims"]:
			part = chatsure.look(case["claim"], sources)
			total += 1
			told += part.verdict != chatsure.NEAR
			good = part.verdict == chatsure.NEAR or (part.verdict == chatsure.YES) == (case["expect"] == "yes")
			wrong += not good
			if not good or verbose:
				print(("     " if good else "WRONG ") + f"{case['claim']!r}: {part.verdict} {part.missing or ''}; wanted {case['expect']}; "
					f"closest: {part.line.text if part.line else None!r}")
	print(f"{name}: plain code told {told} of {total} parts by itself, {wrong} of them wrongly; the rest go to the model")
	return 1 if wrong else 0


if __name__ == "__main__":
	sys.exit(main())
