# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The chat's evaluation sets of documents and questions (tests/eval/chat-docs.json, chat-docs-held.json), judged by plain
code without a model (Phase 2b of docs/PLAN-chatbot.md):
- what the chat takes each message for (claw/chat.py's commands, then claw/chatdocs.py's wish): the item's kind, and for
  a list which list;
- for what plain code answers by itself (a part read aloud, a list, a count, where it mentions something), the answer,
  judged with tests/answercheck.py: what it must say and never say, and the place it must name;
- for a question or a summary, whether the passages a model would be given hold what the answer must say (retrieval),
  with the context of the smallest model the catalog has, so that the passages do not all fit.
Every document is built by tests/chatdocbuild.py in a folder of the script's own, deleted after. No model is run.

	python tests/eval_chatdocs.py [chat-docs | chat-docs-held] [-v]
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

import answercheck  # noqa: E402
import chatdocbuild  # noqa: E402
from visionClaw.claw import chat, chatdocs, documents  # noqa: E402

PLAIN = {chatdocs.READ, chatdocs.LIST, chatdocs.COUNT, chatdocs.MENTIONS}
# The passages a model would be given, in characters: about what the passages' share of the smallest context holds.
RETRIEVAL_CHARS = 1600


def kindOf(message, files):
	kind, _detail = chat.wish(message)
	if kind != chat.TALK:
		return "command", None
	found = chatdocs.wish(message, files, reading=None)
	if found is None:
		return chatdocs.ASK, None
	return found.kind, found


def plainAnswer(found, files):
	item = found.file or files[-1]
	if found.kind == chatdocs.READ:
		answer, reading, _blocks = chatdocs.readAnswer(item, found.part)
		# The whole part, as "next" would give it piece by piece.
		while reading is not None and not reading.done():
			answer += "\n" + chatdocs.nextAnswer(reading)
		return answer
	if found.kind == chatdocs.LIST:
		return chatdocs.listAnswer(item, found.what)
	if found.kind == chatdocs.COUNT:
		return chatdocs.countAnswer(item, found.what)
	return chatdocs.mentionsAnswer(item, found.what)


def run(name, verbose=False):
	folder = tempfile.mkdtemp(prefix="vc-evalchatdocs-")
	try:
		paths, found = chatdocbuild.buildSet(name, folder)
		attached = {key: chatdocs.Attached(path, documents.read(path)) for key, path in paths.items()}
		right, wrongs, counts = 0, [], {}
		for item in found["items"]:
			files = [attached[item["doc"]]]
			kind, wish = kindOf(item["ask"], files)
			problems = []
			if kind != item["kind"]:
				problems.append(f"taken for {kind}, not {item['kind']}")
			elif kind == chatdocs.LIST and wish.what != item.get("what"):
				problems.append(f"the list {wish.what}, not {item.get('what')}")
			answer = ""
			if not problems and kind in PLAIN:
				answer = plainAnswer(wish, files)
				for rule, what in answercheck.judge(answer, [item["ask"], files[0].doc.text()], item):
					if rule != answercheck.MARKDOWN:
						problems.append(f"{rule}: {what}")
				for group in item.get("place", ()):
					if not any(answercheck.has(answer, phrase) for phrase in group):
						problems.append(f"no place: {' or '.join(group)}")
			elif not problems and kind in (chatdocs.ASK, chatdocs.SUMMARY) and item.get("says"):
				question = item["ask"]
				if kind == chatdocs.SUMMARY and chatdocs.isWorkbook(wish.file, wish.part):
					# What the model is given for a workbook: the facts plain code counted, and its first rows.
					given = chatdocs.workbookQuestion(wish.file, chatdocs.workbookFacts(wish.file.doc), 4000)
				elif kind == chatdocs.SUMMARY:
					parts, _place = chatdocs.summaryParts(wish.file, wish.part, 4000)
					given = " ".join(chatdocs.partQuestion(wish.file, part, wish.length) for part in parts)
				else:
					given = " ".join(one.piece.text for one in chatdocs.relevant(files, question, RETRIEVAL_CHARS))
				for group in item["says"]:
					if not any(answercheck.has(given, phrase) for phrase in group if not phrase.startswith("re:")) and not any(
							phrase.startswith("re:") for phrase in group):
						problems.append(f"not in what the model is given: {' or '.join(group)}")
			counts[kind] = counts.get(kind, 0) + 1
			if problems:
				wrongs.append((item, problems, answer))
			else:
				right += 1
			if verbose:
				print(f"--- {item['id']} {item['ask']!r}: {kind}" + (f" ({wish.what})" if wish and wish.what else ""))
				if answer:
					print("   " + answer.replace("\n", "\n   "))
		print(f"{name}: {right} of {len(found['items'])} right by plain code. Kinds: "
			+ ", ".join(f"{kind} {count}" for kind, count in sorted(counts.items())))
		for item, problems, answer in wrongs:
			print(f"  {item['id']} {item['ask']!r}: " + "; ".join(problems))
			if answer and not verbose:
				print("     " + answer.replace("\n", "\n     ")[:600])
		return right, len(found["items"])
	finally:
		shutil.rmtree(folder, ignore_errors=True)


def main():
	sys.stdout.reconfigure(errors="replace")
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")] or ["chat-docs"]
	for name in names:
		run(name, "-v" in sys.argv)


if __name__ == "__main__":
	main()
