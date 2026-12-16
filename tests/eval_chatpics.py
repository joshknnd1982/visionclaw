# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""The chat's evaluation sets of pictures, scanned pages, charts and equations (tests/eval/chat-pics.json, chat-pics-held.json),
judged by plain code without a model (Phase 3 of docs/PLAN-chatbot.md):
- what the chat takes each message for, in the order the chat reads it: a command (claw/chat.py), then claw/chatpics.py's
  wish, then claw/chatdocs.py's; a message neither takes is "ask" where a file that is no picture is attached (it goes to
  the model with the file's passages) and "talk" where only pictures or nothing are;
- the answer of every item plain code answers from a file by itself: when and where a photo was taken, a chart's numbers
  from its own data, an equation from the file, a list and a count, judged with tests/answercheck.py.
The answers of the model, of NVDA's OCR and of Windows' PDF renderer are judged by tests/live_chatpics.py. Every file is
built by tests/picbuild.py in a folder of the script's own, deleted after. No model is run.

	python tests/eval_chatpics.py [chat-pics | chat-pics-held] [-v]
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

import answercheck  # noqa: E402
import picbuild  # noqa: E402
from visionClaw.claw import chat, chatdocs, chatpics, documents  # noqa: E402
from visionClaw.claw.documents import mathml, model  # noqa: E402

KINDS = {
	chatpics.ASK: "ask", chatpics.TEXT: "text", chatpics.TAKEN: "taken", chatpics.PLACE: "place", chatpics.CHART: "chart",
	chatpics.EQUATION: "equation", chatpics.EQUATION_PAGE: "equation page", chatpics.EXPLAIN: "explain",
	chatpics.NO_PICTURE: "no picture"}
DOCS = {chatdocs.READ: "read", chatdocs.LIST: "list", chatdocs.COUNT: "count", chatdocs.MENTIONS: "mentions",
	chatdocs.SUMMARY: "summary"}


# What the chat's OCR reads in each picture file when it is attached, as picbuild drew it: a stand-in for NVDA's OCR,
# which tests/live_chatpics.py runs for real (Windows' own OCR).
OCR = {
	"sign": "\n".join(picbuild.SIGN_LINES),
	"chartPicture": "\n".join((picbuild.CHART_TITLE, " ".join(month for month, _value in picbuild.CHART_BARS))),
	"photo": "", "equationPicture": ""}


def attached(made, keys):
	"""The files of an item, attached in order, as the chat holds them."""
	files = []
	for number, key in enumerate(keys, 1):
		path = made[key]
		if path.lower().endswith(chatdocs.PICTURE_ENDINGS):
			doc = chatpics.readPicture(path)
			doc.info["ocr"] = OCR.get(key, "")
		else:
			doc = documents.read(path)
		files.append(chatdocs.Attached(path, doc, number))
	return files


def kindOf(message, files):
	"""(the kind the set names, what plain code found)."""
	kind, _detail = chat.wish(message)
	if kind != chat.TALK:
		return "command", None
	pic = chatpics.wish(message, files)
	if pic is not None:
		return KINDS.get(pic.kind, pic.kind), pic
	found = chatdocs.wish(message, files)
	if found is not None and found.kind in DOCS:
		return DOCS[found.kind], found
	if any(item.doc.kind != chatpics.PICTURE for item in files):
		return "ask", found
	return "talk", found


def plainAnswer(kind, found, files, message):
	"""What plain code answers by itself from a file, or None where the model, OCR or Windows' renderer answers."""
	if kind == "taken":
		return chatpics.takenAnswer(found.target.item)
	if kind == "place":
		return chatpics.placeAnswer(found.target.item)
	if kind == "chart" and found.item is not None:
		block, _index = chatpics.blockNumbered(found.item, model.CHART, found.number)
		return chatpics.chartText(block.chart, message) if block is not None else ""
	if kind == "equation" and found.item is not None:
		block, _index = chatpics.blockNumbered(found.item, model.MATH, found.number)
		if block is None:
			return ""
		line = block.text or mathml.lineOf(mathml.mathmlOf(block))
		return line + "\n" + mathml.spokenLine(line)
	if kind == "list":
		return chatdocs.listAnswer(found.file or files[-1], found.what)
	if kind == "count":
		item = found.file or files[-1]
		if item.doc.of(model.SCANNED):
			return None
		return chatdocs.countAnswer(item, found.what)
	return None


def run(name, verbose=False):
	with open(os.path.join(os.path.dirname(__file__), "eval", name + ".json"), encoding="utf-8") as f:
		items = json.load(f)["items"]
	folder = tempfile.mkdtemp(prefix="vc-eval-pics-")
	try:
		made = picbuild.every(folder)
		kindsRight = answersRight = answersJudged = 0
		misses = []
		for item in items:
			files = attached(made, item["files"])
			kind, found = kindOf(item["ask"], files)
			ok = kind == item["kind"] and (kind != "list" or not item.get("what") or found.what == item["what"])
			kindsRight += ok
			if not ok:
				misses.append(f"kind: {item['ask']!r} with {item['files']}: {kind}, the set says {item['kind']}")
				continue
			answer = plainAnswer(kind, found, files, item["ask"])
			if answer is None:
				continue
			answersJudged += 1
			never = [phrase for group in item.get("never", ()) for phrase in ([group] if isinstance(group, str) else group)]
			problems = answercheck.expected(answer, {"says": item.get("says", ()), "never": never})
			if problems:
				misses.append(f"answer: {item['ask']!r}: {problems}\n    {answer!r}")
			else:
				answersRight += 1
			if verbose:
				print(f"{item['ask']!r} -> {answer!r}")
		print(f"{name}: the kind right for {kindsRight} of {len(items)}; plain code's answers right for {answersRight} of "
			f"{answersJudged}")
		for miss in misses:
			print(" -", miss)
		return kindsRight, len(items), answersRight, answersJudged
	finally:
		shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
	names = [arg for arg in sys.argv[1:] if not arg.startswith("-")] or ["chat-pics"]
	for setName in names:
		run(setName, "-v" in sys.argv)
