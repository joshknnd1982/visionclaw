# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The chat's evaluation sets of tables and arithmetic (tests/eval/chat-data.json, chat-data-held.json), judged by plain code
without a model (Phase 4 of docs/PLAN-chatbot.md):
- what the chat takes each message for: a calculation or a value looked up in a table (table), a cell by its reference
  (cell), a cell's formula (formula), arithmetic in ordinary talk (arith), else what claw/chatpics.py and claw/chatdocs.py
  take it for, else talk (ask);
- for an item marked plain, that plain code read the whole question by itself, and its answer, judged with
  tests/answercheck.py: what it must say and never say, and the cells it must name;
- for an item that may leave fields to the model, whether plain code read it by itself all the same (then its answer is
  judged too), or which fields of the small form it leaves to the model.
Every document is built by tests/databuild.py in a folder of the script's own, deleted after. No model is run.

	python tests/eval_chatdata.py [chat-data | chat-data-held] [-v]
"""
import builtins
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import answercheck  # noqa: E402
import databuild  # noqa: E402
from visionClaw.claw import chat, chatdata, chatdocs, chatpics, documents  # noqa: E402

DATA = (chatdata.TABLE, chatdata.CELL, chatdata.FORMULA, chatdata.ARITH)


def kindOf(message, files):
	"""(what the chat takes a message for, the wish of chatdata or None)."""
	kind, _detail = chat.wish(message)
	if kind != chat.TALK:
		return "command", None
	found = chatdata.wish(message, files)
	if found is not None:
		return found.kind, found
	pic = chatpics.wish(message, files, None, None)
	if pic is not None:
		return "picture", None
	docs = chatdocs.wish(message, files)
	if docs is None:
		return chatdocs.ASK, None
	return docs.kind, docs


def judge(answer, item, files):
	problems = []
	sources = [item["ask"]] + [one.doc.text() for one in files]
	for rule, what in answercheck.judge(answer, sources, item):
		if rule not in (answercheck.MARKDOWN,):
			problems.append(f"{rule}: {what}")
	for group in item.get("cells", ()):
		if not any(answercheck.has(answer, ref) for ref in group):
			problems.append(f"no cell: {' or '.join(group)}")
	return problems


def run(name, verbose=False):
	folder = tempfile.mkdtemp(prefix="vc-evalchatdata-")
	try:
		paths, found = databuild.buildSet(name, folder)
		attached = {key: chatdocs.Attached(path, documents.read(path)) for key, path in paths.items()}
		right, wrongs, counts, plainRead = 0, [], {}, 0
		for item in found["items"]:
			files = [attached[item["doc"]]] if item["doc"] else []
			kind, wish = kindOf(item["ask"], files)
			problems = []
			answer = ""
			if kind != item["kind"]:
				problems.append(f"taken for {kind}, not {item['kind']}")
			elif kind in DATA:
				ready = wish.ready()
				if ready:
					plainRead += 1
					answer, _forModel = chatdata.plainAnswer(wish)
					if item.get("says") or item.get("cells"):
						problems += judge(answer, item, files)
				elif item.get("plain"):
					problems.append(f"plain code left {', '.join(wish.missing) or 'the sum'} to the model")
			counts[kind] = counts.get(kind, 0) + 1
			if problems:
				wrongs.append((item, problems, answer, wish))
			else:
				right += 1
			if verbose:
				print(f"--- {item['id']} {item['ask']!r}: {kind} {wish!r}" if wish is not None else
					f"--- {item['id']} {item['ask']!r}: {kind}")
				if answer:
					print("   " + answer.replace("\n", "\n   "))
		total = len(found["items"])
		print(f"{name}: {right} of {total} right by plain code; plain code read {plainRead} by itself. Kinds: "
			+ ", ".join(f"{kind} {count}" for kind, count in sorted(counts.items())))
		for item, problems, answer, wish in wrongs:
			print(f"  {item['id']} {item['ask']!r}: " + "; ".join(problems))
			if wish is not None and not verbose:
				print(f"     {wish!r}")
			if answer and not verbose:
				print("     " + answer.replace("\n", "\n     ")[:700])
		return right, total
	finally:
		shutil.rmtree(folder, ignore_errors=True)


def main():
	sys.stdout.reconfigure(errors="replace")
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")] or ["chat-data"]
	for name in names:
		run(name, "-v" in sys.argv)


if __name__ == "__main__":
	main()
