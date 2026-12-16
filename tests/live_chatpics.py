# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

"""Pictures, scanned pages, charts and equations in the VisionClaw chat with a real model (Phase 3 of docs/PLAN-chatbot.md):
every message of an evaluation set (tests/eval/chat-pics.json, or chat-pics-held.json with VC_SET=chat-pics-held) sent
through the chat's own turns (chattools.Session) about the pictures and documents tests/picbuild.py makes in a folder of the
script's own. For each set of files a new chat is begun and the files attached as the user would; then their messages are
sent one after another. What NVDA gives the chat inside NVDA is stood in for by the same parts of Windows and NVDA
(tests/winocr.py): Windows' own OCR for NVDA's OCR, NVDA's own MathCAT for its math speech; the PDF renderer is the chat's
own, Windows' PDF renderer through psrun as inside NVDA (chatfiles.renderRunner). Plain code judges every answer with
tests/answercheck.py: what it must say and never say, that a reading from a picture says it is one, and that an equation's
page holds its MathML. Every answer is printed whole with how long it took. VisionClaw's log runs at Detailed in the
script's folder, and the script checks that none of the pictures' words reached it, and that the work folder is empty at
the end. Nothing is spoken, nothing on the computer is changed, no file of the user's is read. Read every answer.

	python -u tests/live_chatpics.py MODELS_FOLDER MODELID [MODELID ...]

VC_BACKEND=cpu runs the model on the processor alone; VC_ONLY=3,7 runs only those items (their numbers in the set, from 1).
After the set, two messages about a scan whose stored picture is too small to read from are sent too (RENDERED), so that
Windows' own PDF renderer runs inside the chat's turn; they are counted on their own. VC_ONLY=r sends only those.
"""
import builtins
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import types

import harness

builtins._ = getattr(builtins, "_", None) or (lambda text: text)
sys.modules.setdefault("addonHandler", types.SimpleNamespace(initTranslation=lambda: None))

import answercheck  # noqa: E402
import picbuild  # noqa: E402
import winocr  # noqa: E402
from visionClaw import chatfiles, chattools  # noqa: E402
from visionClaw.claw import busy, catalog, chat, debuglog, runtime  # noqa: E402
from visionClaw.claw import speed as speedWords  # noqa: E402
from visionClaw.claw.documents import render  # noqa: E402

THOUGHTS = ("<think>", "</think>", "<|channel>", "<channel|>")
PICTURE_FILES = {"photo", "sign", "chartPicture", "equationPicture", "scanned"}
SAYS_PICTURE = re.compile(r"\b(?:picture|photo|drawing|pic)\b", re.IGNORECASE)
SAID_FROM_PICTURE = re.compile(r"read from|\bOCR\b|read by the model|read by eye|from the picture|taken from", re.IGNORECASE)


# Not of the set: a scanned page the chat must have Windows render (picbuild.smallScan), asked about after the set.
RENDERED = [
	{"files": ["smallScan"], "ask": "read page 1", "kind": "read", "says": [["Receipt 9902"], ["12.35"]]},
	{"files": ["smallScan"], "ask": "what is the total on the receipt?", "kind": "ask", "says": [["12.35"]]}]


def fromPicture(item):
	"""Whether the item's answer is a reading from a picture, which must say it is one."""
	if item["kind"] not in ("ask", "text", "equation", "read"):
		return False
	if item["kind"] == "equation" and not set(item["files"]) & PICTURE_FILES:
		return False
	return set(item["files"]) <= PICTURE_FILES and bool(item["files"]) or bool(SAYS_PICTURE.search(item["ask"]))


def groups(items, only):
	"""The items in groups of the same files, in the set's order: [(files, [(number, item)])]."""
	found = []
	for number, item in enumerate(items, 1):
		if only and str(number) not in only:
			continue
		key = tuple(item["files"])
		if found and found[-1][0] == key:
			found[-1][1].append((number, item))
		else:
			found.append((key, [(number, item)]))
	return found


def run(folder, modelId, logFolder, made, items):
	chosen = {"backend": os.environ.get("VC_BACKEND", "auto"), "visionModel": modelId, "coderModel": modelId}
	cat = catalog.Catalog(folder)
	entry = cat.get(modelId)
	if entry is None or not cat.isInstalled(entry):
		print(f"{modelId}: not on this computer, skipped.")
		return [], 0, 0
	rt = runtime.ModelRuntime(harness.ENGINE_DIR, cat, lambda: chosen)
	spoken, said, pages = [], [], []

	class Speaker:
		def __init__(self, cancel, onFirst):
			self.onFirst = onFirst

		def feed(self, text):
			if text:
				self.onFirst()
				spoken.append(text)

		def flush(self):
			pass

	plugin = types.SimpleNamespace(
		models=cat, runtime=rt, board=busy.Board(None, lambda: 0), speedsKept=speedWords.Kept(), dataDir=logFolder,
		workDir=os.path.join(logFolder, "work"), clawTask=None, orchestrator=None, skills=None, _speakingCancel=None)
	session = chattools.Session(plugin, said.append, Speaker, lambda function, *args: function(*args), model=modelId)
	session.ocr = winocr.lines
	session.renderer = chatfiles.renderRunner
	session.mathSpeech = winocr.mathSpeech
	session.showPage = lambda html, title, math=False: pages.append((html, title, math))
	only = set(filter(None, os.environ.get("VC_ONLY", "").split(",")))
	problems, right, total = [], 0, 0
	print(f"\n===== {catalog.displayName(entry)} =====")
	try:
		extra = [] if only and only != {"r"} else [(files, [(f"r{at}", item) for at, (_n, item) in enumerate(numbered, 1)])
			for files, numbered in groups(RENDERED, None)]
		for files, numbered in groups(items, only) + extra:
			session.newChat()
			if files:
				done = threading.Event()
				started = time.time()
				refused = session.attach([made[key] for key in files], lambda turn: done.set())
				if refused:
					problems.append(f"{files}: attaching refused: {refused}")
					continue
				done.wait(600)
				print(f"\n##### {', '.join(os.path.basename(made[key]) for key in files)} ({time.time() - started:.1f} s)\n"
					"  [attached] " + " | ".join(said))
			else:
				print("\n##### no file attached")
			del said[:]
			for number, item in numbered:
				del spoken[:]
				del pages[:]
				started = time.time()
				finished = threading.Event()
				refused = session.send(item["ask"], "auto", None, lambda turn: finished.set())
				if refused:
					problems.append(f"{number}: refused: {refused}")
					continue
				finished.wait(1200)
				seconds = time.time() - started
				turn = session.conversation.turns[-1]
				answer, state, added = turn.shown(), turn.state, turn.added
				if not str(number).startswith("r"):
					total += 1
				never = [phrase for group in item.get("never", ()) for phrase in ([group] if isinstance(group, str) else group)]
				wrong = [f"{rule}: {what}" for rule, what in answercheck.judge(
					answer + "\n" + (added or ""), [item["ask"]], {"says": item.get("says", ()), "never": never})
					if rule != answercheck.MARKDOWN]
				if state != chat.DONE:
					wrong.append(f"ended {state}")
				if any(mark in answer for mark in THOUGHTS):
					wrong.append("a thought in the answer")
				if fromPicture(item) and not SAID_FROM_PICTURE.search(answer):
					wrong.append("a reading from a picture that does not say it is one")
				if item["kind"] == "equation page" and not any("<math" in html for html, _title, _math in pages):
					wrong.append("no page with the equation's MathML")
				print(f"\n--- {number} {item['ask']!r} ({item['kind']}, {seconds:.1f} s)")
				print(answer)
				if added:
					print(f"  [added by plain code] {added}")
				if spoken and " ".join(spoken).strip() != answer.strip():
					print("  [spoken] " + " ".join(" ".join(spoken).split()))
				for html, title, math in pages:
					print(f"  [page] {title}" + (" (with MathML)" if "<math" in html else ""))
				if said:
					print("  [said] " + " | ".join(said))
					del said[:]
				if session.record and session.record.speeds:
					print("  [speed] " + speedWords.text(session.record).replace("\n", " | "))
				if wrong:
					print("  [WRONG] " + "; ".join(wrong))
					problems.append(f"{number} {item['ask']!r}: " + "; ".join(wrong))
				elif not str(number).startswith("r"):
					right += 1
	finally:
		rt.stop()
	return problems, right, total


def main():
	sys.stdout.reconfigure(errors="replace")
	if len(sys.argv) < 3:
		sys.exit(__doc__)
	folder, models = sys.argv[1], sys.argv[2:]
	name = os.environ.get("VC_SET", "chat-pics")
	with open(os.path.join(os.path.dirname(__file__), "eval", name + ".json"), encoding="utf-8") as f:
		items = json.load(f)["items"]
	logFolder = tempfile.mkdtemp(prefix="vc-livechatpics-")
	problems = []
	try:
		debuglog.start(os.path.join(logFolder, "logs"), debuglog.DETAILED)
		made = picbuild.every(os.path.join(logFolder, "files"))
		for modelId in models:
			wrong, right, total = run(folder, modelId, logFolder, made, items)
			print(f"\n{modelId} on {name}: {right} of {total} right by plain code's judging.")
			problems += [f"{modelId}: {problem}" for problem in wrong]
		debuglog.log("test", "AFTER-THE-CHAT")
		text = open(debuglog.path(), encoding="utf-8").read()
		words = list(picbuild.SIGN_LINES) + [line for page in picbuild.SCAN_PAGES for line in page] + [picbuild.CHART_TITLE]
		leaked = [word for word in words if word.lower() in text.lower()]
		if leaked:
			problems.append(f"in VisionClaw's log: {leaked[:5]}")
		print(f"\nVisionClaw's log at Detailed held {len(text.splitlines())} lines" + (
			", none with the pictures' words." if not leaked else f", with the pictures' words: {leaked[:5]}"))
		work = os.path.join(logFolder, "work")
		left = [entry for entry in os.listdir(work)] if os.path.isdir(work) else []
		if left:
			problems.append(f"left in the work folder: {left}")
		else:
			print("Nothing was left in the work folder.")
	finally:
		debuglog.stop()
		render.clean(os.path.join(logFolder, "work"))
		shutil.rmtree(logFolder, ignore_errors=True)
	print("\n" + ("\n".join(problems) if problems else "Every check passed. Read every answer."))


if __name__ == "__main__":
	main()
