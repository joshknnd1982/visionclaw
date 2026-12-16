# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The chat's evaluation sets of which way a message goes (tests/eval/chat-do.json, and chat-do-held.json held out),
judged by plain code without a model (Phase 6 of docs/PLAN-chatbot.md): talk (the chat's own model answers), do (handed to
the orchestrator as a request), look (handed to it as a request that only finds something out), form (the model is asked in
one small form), file, calc or search (the earlier phases), and, for do and look, whether VisionClaw first goes to the
window that was in front when the chat opened. The way is read by the same function the chat uses (claw/chatdo.route),
with the stand-in tools of the live test, which offer every job. The attached files are written in a folder of the
script's own, deleted after. No model is run, nothing goes online and nothing is done on the computer.

	python tests/eval_chatdo.py [chat-do | chat-do-held] [-v]
"""
import builtins
import datetime
import json
import os
import shutil
import sys
import tempfile
import types

import harness  # noqa: F401

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

from visionClaw.claw import chatdo, chatdocs, documents  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# What the evaluation sets call each way, by the kind the chat gives it.
NAMES = {
	chatdo.CALC: "calc", chatdo.PICTURE: "file", chatdo.FILE: "file", chatdo.SEARCH: "search", chatdo.DO: "do",
	chatdo.LOOK: "look", chatdo.FORM: "form", chatdo.TALK: "talk"}


def registry():
	"""The live test's stand-in tools, which offer every job and change nothing."""
	import live_orchestrator
	return live_orchestrator.makeRegistry(None, {})


def attachedFiles(folder, texts, names):
	found = []
	for number, name in enumerate(names or (), 1):
		path = os.path.join(folder, name)
		if not os.path.exists(path):
			with open(path, "w", encoding="utf-8") as handle:
				handle.write(texts[name])
		found.append(chatdocs.Attached(path, documents.read(path), number))
	return found


def judge(item, files, tools, today):
	"""(whether the item is right, the reasons it is not, the way found)."""
	way = chatdo.route(item["message"], files, tools, setting=item.get("setting", "auto"), today=today)
	got = NAMES.get(way.kind, way.kind)
	reasons = []
	if got != item["expect"]:
		reasons.append(f"expected {item['expect']}, got {got}")
	if "window" in item and got in ("do", "look") and bool(way.window) != bool(item["window"]):
		reasons.append(f"window: expected {item['window']}, got {way.window}")
	return not reasons, reasons, way


def main():
	args = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
	verbose = "-v" in sys.argv
	name = args[0] if args else "chat-do"
	with open(os.path.join(HERE, "eval", f"{name}.json"), encoding="utf-8") as handle:
		data = json.load(handle)
	today = datetime.date(2026, 12, 16)
	folder = tempfile.mkdtemp(prefix="vc-evaldo-")
	tools = registry()
	right, total, kinds = 0, 0, {}
	try:
		for item in data["items"]:
			files = attachedFiles(folder, data.get("files", {}), item.get("attached"))
			ok, reasons, way = judge(item, files, tools, today)
			total += 1
			right += ok
			done = kinds.setdefault(item["expect"], [0, 0])
			done[0] += ok
			done[1] += 1
			if not ok or verbose:
				mark = "ok  " if ok else "MISS"
				print(f"{mark} {item['id']}: {item['message']!r} -> {NAMES.get(way.kind, way.kind)}"
					+ (f" ({way.recipe})" if way.recipe else "") + (f", window {way.window}" if way.kind in (chatdo.DO, chatdo.LOOK) else "")
					+ (f"  [{way.why}]" if verbose and way.why else "") + (f"  ({'; '.join(reasons)})" if reasons else ""))
	finally:
		shutil.rmtree(folder, ignore_errors=True)
	print(f"\n{name}: {right} of {total} right.")
	for kind, (good, count) in sorted(kinds.items()):
		print(f"  {kind}: {good} of {count}")
	return 0 if right == total else 1


if __name__ == "__main__":
	sys.exit(main())
