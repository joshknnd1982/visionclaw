# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The chat's evaluation sets of messages that must and must not search the internet (tests/eval/chat-search.json, and
chat-search-held.json held out), judged by plain code without a model (Phase 5 of docs/PLAN-chatbot.md):
- whether the chat searches, and why (claw/websearch.py's wish): said, changes, world (the model is then asked in one small
  form), none, or off (the user said to search and the setting is Never);
- whether a message that leans on earlier ones is seen to lean;
- the words searched for: plain code's from the message, or, where the item gives what a model might propose, what plain
  code keeps of it (keptQuery); the words they must hold and must never hold.
The attached files are text files written in a folder of the script's own, deleted after. No model is run, nothing goes
online.

	python tests/eval_chatsearch.py [chat-search | chat-search-held] [-v]
"""
import builtins
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw.claw import chatdocs, documents, websearch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WORD = re.compile(r"[A-Za-z0-9][\w'+.&@:\\-]*")


def attachedFiles(folder, texts, names):
	found = []
	for number, name in enumerate(names or (), 1):
		path = os.path.join(folder, name)
		with open(path, "w", encoding="utf-8") as handle:
			handle.write(texts[name])
		found.append(chatdocs.Attached(path, documents.read(path), number))
	return found


def has(query, word):
	"""Whether the query holds a word, as a whole word, case aside."""
	return any(token.lower().strip(".,;:!?") == word.lower() for token in WORD.findall(query)) or (
		" " in word and word.lower() in query.lower()) or (len(word) > 4 and word.lower() in query.lower() and "@" in word)


def judge(item, files, today):
	"""(whether the item is right, the reasons it is not, what was found)."""
	setting = item.get("setting", websearch.AUTO)
	earlier = item.get("earlier", [])
	want = websearch.wish(item["message"], setting, files, earlier, today)
	got = want.reason if want is not None else "none"
	reasons = []
	if got != item["expect"]:
		reasons.append(f"expected {item['expect']}, got {got}")
	query = ""
	if want is not None and want.reason != websearch.OFF:
		if "leans" in item and bool(want.leans) != bool(item["leans"]):
			reasons.append(f"leans: expected {item['leans']}, got {want.leans}")
		if "proposed" in item:
			query = websearch.keptQuery(item["proposed"], item["message"], earlier, files)
		else:
			query = want.query
		for word in item.get("query", []):
			if not has(query, word):
				reasons.append(f"the query lacks {word!r}")
		for word in item.get("notInQuery", []):
			if has(query, word) or word.lower() in query.lower():
				reasons.append(f"the query holds {word!r}")
		if not query.strip() and item["expect"] in ("said", "changes", "world"):
			reasons.append("the query is empty")
	return not reasons, reasons, got, query


def main():
	args = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	verbose = "-v" in sys.argv
	name = args[0] if args else "chat-search"
	with open(os.path.join(HERE, "eval", f"{name}.json"), encoding="utf-8") as handle:
		data = json.load(handle)
	today = datetime.date.fromisoformat(data.get("today", "2026-12-16"))
	folder = tempfile.mkdtemp(prefix="vc-evalsearch-")
	right, total, kinds = 0, 0, {}
	try:
		for item in data["items"]:
			files = attachedFiles(folder, data.get("files", {}), item.get("attached"))
			ok, reasons, got, query = judge(item, files, today)
			total += 1
			right += ok
			expect = item["expect"]
			done = kinds.setdefault(expect, [0, 0])
			done[0] += ok
			done[1] += 1
			if not ok or verbose:
				mark = "ok  " if ok else "MISS"
				print(f"{mark} {item['id']}: {item['message']!r} -> {got}, query {query!r}" + (
					f"  ({'; '.join(reasons)})" if reasons else ""))
	finally:
		shutil.rmtree(folder, ignore_errors=True)
	print(f"\n{name}: {right} of {total} right.")
	for kind, (good, count) in sorted(kinds.items()):
		print(f"  {kind}: {good} of {count}")
	return 0 if right == total else 1


if __name__ == "__main__":
	sys.exit(main())
