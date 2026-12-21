# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""How often the search of the VisionClaw chat misses the passage that answers (idea 21 of docs/PLAN-chatbot.md, Group 8c):
the questions of tests/eval/chat-meaning-held.json about eight documents this script makes in a folder of its own, deleted
after. For each question it takes the passages the chat would give a model (chatdocs.relevant, with the room and the
fallback chattools.Session._answer uses) and looks whether the one that answers is among them. No model is run.

	python tests/eval_meaning.py [-v]

Four settings: the question's own document alone; all eight attached; all eight beside one long document (README.md, the
user guide of VisionClaw, about 450,000 characters); and each of them with the three passages the very smallest models get.
"""
import builtins
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import chatdocbuild  # noqa: E402
from visionClaw.claw import chat, chatdocs, documents, reading  # noqa: E402
from visionClaw.claw.memory import wordList  # noqa: E402

SET = "chat-meaning-held"
# The context the catalog gives the models that see, and the smallest the runtime starts with.
CONTEXT = 16384
README = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")


def attach(folder, name=SET):
	paths, found = chatdocbuild.buildSet(name, folder)
	return {key: chatdocs.Attached(path, documents.read(path)) for key, path in paths.items()}, found


def given(files, question, limit=None, chars=None):
	"""The passages the chat gives a model for a question, as chattools.Session._answer takes them."""
	return chatdocs.relevant(files, question,
		chars or chat.filesShare(reading.CHAT_PASSAGES, CONTEXT, None), limit=limit, fallback=chatdocs.refersToFile(question))


def answers(item, passages, files):
	return any(one.item is files[item["doc"]] and " ".join(item["answer"].split()) in " ".join(one.piece.text.split())
		for one in passages)


def settings(files, long):
	every = list(files.values())
	return (
		("its own document alone", lambda item: [files[item["doc"]]], None),
		("its own document alone, 3 passages", lambda item: [files[item["doc"]]], chatdocs.SMALL_CHOICES),
		("all eight documents", lambda item: every, None),
		("all eight documents, 3 passages", lambda item: every, chatdocs.SMALL_CHOICES),
		("all eight and a long one", lambda item: every + [long], None),
		("all eight and a long one, 3 passages", lambda item: every + [long], chatdocs.SMALL_CHOICES),
	)


def sharesWord(item, files):
	"""Whether the question shares a telling word with the passage that answers it."""
	piece = next(one for one in files[item["doc"]].pieces if item["answer"] in " ".join(one.text.split()))
	return bool(set(wordList(item["ask"])) & set(wordList(f"{piece.title}\n{piece.text}")))


def main():
	sys.stdout.reconfigure(errors="replace")
	verbose = "-v" in sys.argv
	folder = tempfile.mkdtemp(prefix="vc-evalmeaning-")
	try:
		files, found = attach(folder)
		long = chatdocs.Attached(README, documents.read(README))
		items = found["items"]
		sharing = {item["id"]: sharesWord(item, files) for item in items}
		print(f"{len(items)} questions; {sum(sharing.values())} share a word with the passage that answers, "
			f"{len(items) - sum(sharing.values())} share none. Room for passages: "
			f"{chat.filesShare(reading.CHAT_PASSAGES, CONTEXT, None)} characters of a context of {CONTEXT}.")
		for name, which, limit in settings(files, long):
			missed, nothing = [], 0
			for item in items:
				got = given(which(item), item["ask"], limit)
				nothing += not got
				if not answers(item, got, files):
					missed.append(item)
			print(f"{name}: missed {len(missed)} of {len(items)} ({100 * len(missed) // len(items)} percent); "
				f"no passage given at all for {nothing}; of the missed, {sum(1 for one in missed if sharing[one['id']])} share a word.")
			if verbose:
				for item in missed:
					print(f"   {item['id']} {item['doc']}: {item['ask']}")
	finally:
		shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
	main()
